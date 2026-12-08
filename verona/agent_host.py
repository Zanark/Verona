"""Dedicated warm host and bounded native-push coordination; no narration hooks."""

import hashlib
import base64
import json
import math
import os
import re
import secrets
import socket
import sys
import threading
import time
import uuid
from contextlib import ExitStack

from .agent import private_descriptor, read_descriptor
from .agent_speech import SpeechWorker
from .engine import FaceEngine, expression_condition, validate_expression_gain
from .server import State
from .speech import validate_text
from .session_config import appearance, colors_patch, new_head_model


TERMINAL = {"completed", "failed", "cancelled"}


class AgentBridge:
    def __init__(self, state: State, path, speech: SpeechWorker, *, shared_key=None) -> None:
        self.state, self.path, self.speech = state, path, speech
        self.condition = threading.Condition()
        self.ready = False
        self.closed = False
        self.child = self.reader = None
        self.descriptor = None
        self.job = None
        self.version = 0
        self.fault = None
        self.listener = self.connection = self.writer = None
        self.appearance = state.appearance or appearance(session=path.stem)
        self.pending_appearance = None
        self.controls = []
        self.config_error = None
        self.shared_key = shared_key
        self.preview_request = self.preview_result = None
        self.process_identity = None

    def listen(self) -> int:
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.listener.settimeout(1)
        return self.listener.getsockname()[1]

    def attach(self, child, server) -> None:
        from .resources import process_identity
        self.process_identity = process_identity(os.getpid())
        self.child = child
        descriptor = {"version": 1, "port": server.server_port, "token": self.state.token,
                      "pid": os.getpid(), "instance": uuid.uuid4().hex}
        private_descriptor(self.path, descriptor)
        self.descriptor = descriptor
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def snapshot(self) -> dict:
        result = {"ready": self.ready and not self.closed, "version": self.version,
                  "processIdentity": self.process_identity,
                  "instance": self.descriptor["instance"] if self.descriptor else None,
                  "voice": self.state.voice_owner.voice if self.state.voice_owner else next(
                      (c["value"] for c in self.controls if c["id"] == "voice"), self.state.default_voice),
                  "voiceOwnership": 1 if self.state.voice_owner else None,
                  "reservedVoices": self.state.voice_owner.voices if self.state.voice_owner else [],
                  "appearance": self.appearance,
                  "appearancePending": self.pending_appearance is not None,
                  "controls": self.controls,
                  "sharing": self.shared_key is not None,
                  "state": "disconnected" if self.closed else "failed" if self.fault
                  else "idle" if self.ready else "starting"}
        if self.fault:
            result["error"] = self.fault
        if self.job:
            result.update({k: v for k, v in self.job.items()
                           if k not in ("fingerprint", "cancel", "started")})
        return result

    def _send(self, payload: dict) -> None:
        try:
            self.writer.write(json.dumps(payload, ensure_ascii=True) + "\n")
            self.writer.flush()
        except (OSError, ValueError) as error:
            self.ready = False
            self.fault = "Owned native player disconnected; no speech was retried."
            if self.job and self.job["state"] not in TERMINAL:
                self.job["cancel"].set()
                self.job.update(state="failed", error=self.fault)
            self.version += 1
            self.condition.notify_all()
            raise RuntimeError(self.fault) from error

    def command(self, request: object) -> dict:
        if not isinstance(request, dict) or not isinstance(request.get("action"), str):
            raise ValueError("Supply one agent action.")
        action = request["action"]
        request = dict(request)
        key = request.pop("sharedKey", None)
        allowed = {"status": {"action"}, "preview": {"action"}, "cancel": {"action", "id"},
                   "configure": {"action", "colors"}, "close": {"action"},
                   "share": {"action", "brokerKey"}, "unshare": {"action"},
                   "wait": {"action", "id", "version", "seconds"},
                   "say": {"action", "id", "text", "voice", "expression", "intensity", "gain", "mode"}}
        if action == "configure" and set(request) == {"action", "settings"}:
            pass
        elif action not in allowed or set(request) != allowed[action]:
            raise ValueError("Invalid agent action fields.")
        with self.condition:
            if self.shared_key and action not in ("status", "wait", "preview") and (
                    not isinstance(key, str) or not secrets.compare_digest(key, self.shared_key)):
                raise ValueError("This is a shared head; use the manager's shared-client commands.")
            if action == "status":
                return self.snapshot()
            if action == "preview":
                if not self.ready or self.closed or self.fault:
                    raise RuntimeError("Head is not ready for a still preview.")
                if self.preview_request is not None:
                    raise BlockingIOError("A still preview is already pending.")
                self.preview_request, self.preview_result = uuid.uuid4().hex, None
                try:
                    self._send({"action": "preview", "id": self.preview_request})
                    if not self.condition.wait_for(
                            lambda: self.preview_result is not None or self.closed or self.fault, timeout=3):
                        raise TimeoutError("Still preview timed out; speech was not changed.")
                    if self.preview_result is None or self.preview_result.get("error"):
                        raise RuntimeError((self.preview_result or {}).get("error") or
                                           "Head disconnected during still capture.")
                    return self.preview_result
                finally:
                    self.preview_request = None
            if action in ("share", "unshare"):
                if (not self.ready or self.closed or self.fault
                        or (self.job and self.job["state"] not in TERMINAL)):
                    raise BlockingIOError("Head must be ready and idle before changing speech ownership.")
                if action == "share":
                    candidate = request["brokerKey"]
                    if not isinstance(candidate, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", candidate):
                        raise ValueError("Invalid private speech-broker key.")
                    self.shared_key = candidate
                else:
                    self.shared_key = None
                return {"state": "shared" if self.shared_key else "independent"}
            if action in ("configure", "close"):
                if not self.ready or self.closed or self.fault:
                    raise RuntimeError("Named player is not ready; no configuration was applied.")
                if action == "close":
                    if self.job and self.job["state"] not in TERMINAL:
                        self.job["cancel"].set()
                    self._send({"action": "close"})
                    self.ready = False
                    return {"state": "closing", "appearance": self.appearance}
                settings = request.get("settings")
                if "settings" in request:
                    if isinstance(settings, dict) and "performance-mode" in settings:
                        raise ValueError("Performance-only mode is fixed at creation; create a new head to change it.")
                    if isinstance(settings, dict) and "mouth-transparency" in settings:
                        raise ValueError("Mouth transparency is fixed at creation; create a new head to change it.")
                    available = {control["id"] for control in self.controls}
                    if (not isinstance(settings, dict) or not settings or set(settings) - available
                            or len(settings) > 1
                            or any(not isinstance(value, (str, bool)) or
                                   (isinstance(value, str) and len(value) > 200)
                                   for value in settings.values())):
                        raise ValueError("Update one available native control at a time.")
                    update = {"settings": settings}
                else:
                    colors = {**self.appearance["colors"], **colors_patch(request["colors"])}
                    update = {"colors": colors}
                if self.pending_appearance is not None:
                    raise BlockingIOError("A color update is awaiting native confirmation; retry shortly.")
                revision = uuid.uuid4().hex
                self.config_error = None
                self.pending_appearance = revision
                self._send({"action": "configure", **update, "revision": revision})
                if not self.condition.wait_for(
                        lambda: self.pending_appearance is None or self.closed or self.fault, timeout=5):
                    raise RuntimeError("Player did not confirm colors; inspect status before retrying.")
                if self.config_error or self.fault or self.closed or (settings is None and self.appearance["colors"] != colors):
                    raise RuntimeError(self.config_error or "Native player could not confirm the requested configuration.")
                return self.snapshot()
            identifier = request["id"]
            if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{32}", identifier):
                raise ValueError("Request ID must contain 32 lowercase hexadecimal characters.")
            if action == "say":
                text = validate_text(request["text"])
                voice = self.snapshot()["voice"] if request["voice"] is None else request["voice"]
                if not isinstance(voice, str) or voice not in [v["name"] for v in self.state.voices]:
                    raise ValueError("Choose one of the installed English voices.")
                expression_condition(self.state.engine.condition, request["expression"], request["intensity"])
                gain = validate_expression_gain(request["gain"])
                if request["mode"] not in ("face", "voice"):
                    raise ValueError("Choose face or voice mode.")
                if request["mode"] == "voice" and request["expression"] != "neutral":
                    raise ValueError("Voice-only mode does not apply facial emotion.")
                payload = {"id": identifier, "text": text, "voice": voice,
                           "expression": request["expression"], "intensity": request["intensity"],
                           "gain": gain, "mode": request["mode"]}
                fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
                if self.job and self.job["id"] == identifier:
                    if self.job["fingerprint"] != fingerprint:
                        raise ValueError("Request ID already belongs to different speech.")
                    return self.snapshot()
                if not self.ready or self.closed:
                    raise RuntimeError("Native agent player is not ready; start/restart this host explicitly.")
                if self.job and self.job["state"] not in TERMINAL:
                    raise BlockingIOError("Agent is already speaking/generating; no request was queued.")
                self.job = {"id": identifier, "state": "generating", "mode": request["mode"],
                            "fingerprint": fingerprint, "cancel": threading.Event(),
                            "started": time.monotonic()}
                self.version += 1
                try:
                    self._send({"action": "say", **payload})
                except RuntimeError as error:
                    self.job.update(state="failed", error=str(error))
                    self.condition.notify_all()
                    raise
                return self.snapshot()
            if not self.job or self.job["id"] != identifier:
                raise ValueError("Request is absent or replaced; it will not be replayed.")
            if action == "cancel" and self.job["state"] not in TERMINAL:
                self.job["cancel"].set()
                self.job["state"] = "cancelling"
                self.version += 1
                self._send({"action": "cancel", "id": identifier})
                self.condition.notify_all()
            elif action == "wait":
                if type(request["version"]) is not int or request["version"] < 0:
                    raise ValueError("Supply a nonnegative status version.")
                seconds = request["seconds"]
                if (isinstance(seconds, bool) or not isinstance(seconds, (float, int))
                        or not math.isfinite(seconds) or not 0 < seconds <= 10):
                    raise ValueError("Wait must be greater than zero and at most ten seconds.")
                self.condition.wait_for(
                    lambda: self.version != request["version"] or self.closed
                    or self.job["id"] != identifier or self.job["state"] in TERMINAL, timeout=seconds)
                if self.job["id"] != identifier:
                    raise ValueError("Request was replaced; inspect the current status.")
            return self.snapshot()

    def generation_stop(self, identifier: object) -> threading.Event:
        with self.condition:
            if (not self.job or self.job["id"] != identifier
                    or self.job["state"] not in ("generating", "cancelling")):
                raise ValueError("Generation does not belong to an active agent request.")
            return self.job["cancel"]

    def event(self, event: dict) -> None:
        with self.condition:
            if event.get("event") == "preview":
                if event.get("id") != self.preview_request or self.preview_request is None:
                    return
                image = event.get("image")
                error = event.get("error")
                if error:
                    self.preview_result = {"error": str(error)[:300]}
                elif (not isinstance(image, str) or not image.startswith("data:image/jpeg;base64,")
                      or len(image) > 28000):
                    self.preview_result = {"error": "Native still preview was invalid or oversized."}
                else:
                    try:
                        raw = base64.b64decode(image.split(",", 1)[1], validate=True)
                        if not raw.startswith(b"\xff\xd8") or not raw.endswith(b"\xff\xd9"):
                            raise ValueError("Invalid JPEG.")
                        self.preview_result = {"image": image, "capturedAt": round(time.time() * 1000)}
                    except ValueError:
                        self.preview_result = {"error": "Native still preview was not a valid JPEG."}
                self.condition.notify_all()
                return
            if event.get("event") == "controls":
                controls = event.get("controls")
                if (not isinstance(controls, list) or len(controls) > 64
                        or any(not isinstance(control, dict) or
                               not isinstance(control.get("id"), str) or
                               not re.fullmatch(r"[a-z0-9-]{1,60}", control["id"])
                               for control in controls)):
                    raise RuntimeError("Invalid native controls metadata.")
                self.controls = controls
                if self.pending_appearance is not None and event.get("revision") == self.pending_appearance:
                    self.config_error = str(event["error"])[:400] if event.get("error") else None
                    self.pending_appearance = None
                self.version += 1
                self.condition.notify_all()
                return
            if event.get("event") == "appearance":
                colors = colors_patch(event.get("colors"))
                if set(colors) != set(self.appearance["colors"]):
                    raise RuntimeError("Native player omitted appearance colors.")
                self.appearance = {**self.appearance, "colors": colors}
                self.state.appearance = self.appearance
                if self.pending_appearance is not None and event.get("revision") == self.pending_appearance:
                    self.config_error = str(event["error"])[:400] if event.get("error") else None
                    self.pending_appearance = None
                self.version += 1
                self.condition.notify_all()
                return
            if event == {"event": "ready"}:
                if not self.closed:
                    self.ready = True
                    self.version += 1
                    self.condition.notify_all()
                return
            if (event.get("event") != "job" or not self.job
                    or event.get("id") != self.job["id"]
                    or not isinstance(event.get("state"), str)
                    or event.get("state") not in TERMINAL | {"playing"}):
                raise RuntimeError("Native player returned an invalid speech acknowledgement.")
            if self.job["state"] in TERMINAL:
                raise RuntimeError("Native player acknowledged a speech request twice.")
            phase = event["state"]
            if phase == "playing":
                self.job["secondsToPlayback"] = time.monotonic() - self.job["started"]
                if not self.job["cancel"].is_set():
                    self.job["state"] = phase
            else:
                self.job["state"] = "cancelled" if self.job["cancel"].is_set() else phase
                self.job["secondsTotal"] = time.monotonic() - self.job["started"]
            if phase == "failed":
                self.job["error"] = str(event.get("error", "Native speech failed."))[:400]
            for name in ("cacheHit", "speechCacheHit"):
                if type(event.get(name)) is bool:
                    self.job[name] = event[name]
            self.version += 1
            self.condition.notify_all()

    def _read(self) -> None:
        try:
            deadline = time.monotonic() + 30
            while not self.closed:
                try:
                    self.connection, _ = self.listener.accept()
                    break
                except socket.timeout:
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Owned native player did not connect in thirty seconds.")
            if self.closed:
                return
            self.connection.settimeout(5)
            self.stream = self.connection.makefile("r", encoding="utf-8")
            hello = json.loads(self.stream.readline(2049))
            if (not isinstance(hello, dict) or set(hello) != {"token"}
                    or not isinstance(hello["token"], str)
                    or not secrets.compare_digest(hello["token"].encode("utf-8"),
                                                  self.state.token.encode("ascii"))):
                raise RuntimeError("Native control connection failed authentication.")
            self.connection.settimeout(None)
            self.writer = self.connection.makefile("w", encoding="utf-8", newline="\n")
            while True:
                line = self.stream.readline(32769)
                if not line:
                    raise RuntimeError("Owned native player exited; no speech was replayed.")
                if len(line) > 32768:
                    raise RuntimeError("Native player returned an oversized acknowledgement.")
                if not line.strip():
                    continue
                event = json.loads(line)
                if not isinstance(event, dict):
                    raise RuntimeError("Native player returned an invalid acknowledgement.")
                self.event(event)
        except (OSError, ValueError, RuntimeError) as error:
            with self.condition:
                self.ready = False
                self.fault = str(error)
                if self.job and self.job["state"] not in TERMINAL:
                    self.job["cancel"].set()
                    self.job.update(state="failed", error=str(error))
                self.version += 1
                self.condition.notify_all()

    def close(self) -> None:
        with self.condition:
            self.closed, self.ready = True, False
            if self.job and self.job["state"] not in TERMINAL:
                self.job["cancel"].set()
                self.job.update(state="failed", error="Named agent host closed before speech completed.")
            self.version += 1
            self.condition.notify_all()
        with ExitStack() as cleanup:
            cleanup.callback(self._remove_descriptor)
            cleanup.callback(self._close_reader)
            cleanup.callback(self.speech.close)

    def _close_reader(self) -> None:
        if self.listener:
            self.listener.close()
        if self.connection:
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError as error:
                print(f"Native control shutdown: {type(error).__name__}", file=sys.stderr)
        if self.reader:
            self.reader.join(timeout=5)
            if self.reader.is_alive():
                raise RuntimeError("Owned native acknowledgement reader did not stop.")
        if self.writer:
            self.writer.close()
        if hasattr(self, "stream"):
            self.stream.close()
        if self.connection:
            self.connection.close()
    def _remove_descriptor(self) -> None:
        if self.descriptor:
            if read_descriptor(self.path)["instance"] != self.descriptor["instance"]:
                raise RuntimeError("Agent descriptor ownership changed; it was not removed.")
            self.path.unlink()
            self.descriptor = None


def host(path, *, model="random", colors=None, voice=None, performance_mode=False,
         mouth_transparency=False) -> None:
    from .maintenance import ensure_available, ensure_head_allowed
    ensure_available()
    ensure_head_allowed(path.stem)
    from .desktop import run_desktop
    if path.exists():
        raise RuntimeError("Session already exists. Stop its host; remove a stale descriptor explicitly after checking ownership.")
    import tempfile
    from pathlib import Path
    from unittest.mock import patch
    from .mesh import claire_topology
    from .variants import prepare_variant
    from .lifecycle import parent_lifetime
    from .voice_ownership import VoiceOwner, ensure_compatible_heads
    ensure_compatible_heads()
    model = new_head_model(model)
    config = appearance(model, colors, path.stem, performance_mode=performance_mode,
                        mouth_transparency=mouth_transparency)
    with parent_lifetime() as stopping, tempfile.TemporaryDirectory(prefix="verona-agent-owned-") as directory:
        owned = Path(directory)
        with (patch("verona.engine.claire_topology", side_effect=lambda n,s,c,f:
                    claire_topology(n,s,owned/"cache",f)),
              patch("verona.speech.ROOT", owned)):
            speech = SpeechWorker()
            owner = None
            try:
                print("Preparing the dedicated warm CPU face and native player...", file=sys.stderr, flush=True)
                if voice is not None and voice not in [row["name"] for row in speech.voices]:
                    raise ValueError("Requested startup voice is not installed; no voice was substituted.")
                owner = VoiceOwner(speech.voices, voice)
                state = State(FaceEngine("mark" if model == "mark" else "claire"),
                              speech.voices, voice_owner=owner)
                state.stop = stopping
                state.static = prepare_variant(state.engine, model)
                state.appearance = config
                state.synthesizer = speech.synthesize
                bridge = AgentBridge(state, path, speech,
                                     shared_key=os.environ.get("VERONA_SHARED_KEY"))
                state.agent = bridge
                if stopping.is_set():
                    raise RuntimeError("Owning manager exited while this head was starting.")
                run_desktop(state, bridge)
            finally:
                try:
                    speech.close()
                finally:
                    if owner:
                        owner.close()
