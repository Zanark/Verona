"""Bounded RAM-only speech arbitration for one explicitly shared warm head."""

from collections import deque
import hashlib
import json
import math
import re
import secrets
import threading
import time
import uuid

from .agent import AgentError
from .session_config import EXPRESSIONS, cosmetic_profile
from .speech import validate_text


TERMINAL = {"completed", "failed", "cancelled", "uncertain"}


def apply_profile(dispatch, profile, *, restore=False):
    settings = dict(profile["settings"])
    hair = None
    if "hairstyle" in settings:
        hair = settings.pop("hair") if "hair" in settings else next(
            (c["value"] for c in dispatch({"action": "status"}).get("controls", [])
             if c["id"] == "hair"), None)
        if type(hair) is not bool:
            raise RuntimeError("Cannot confirm hair visibility before changing hairstyle.")
        settings["hair"] = True
    order = ("presentation", "appearance", "colors", "hair", "hairstyle", "framing", "neck-depth",
             "brow-preset")
    keys = [key for key in order if key in settings]
    keys.extend(key for key in settings if key not in order)
    if restore and "brow-preset" in keys:
        keys.remove("brow-preset")
        keys.append("brow-preset")
    for key in keys:
        value = settings[key]
        result = dispatch({"action": "configure", "settings": {key: value}})
        confirmed = next((c for c in result.get("controls", []) if c["id"] == key), None)
        numeric = confirmed and confirmed.get("type") in {"range", "number"}
        matches = confirmed and (float(confirmed["value"]) == float(value)
                                 if numeric else confirmed["value"] == value)
        if not matches:
            raise RuntimeError(f"Native player did not confirm profile control {key}; inspect before continuing.")
    if hair is False:
        result = dispatch({"action": "configure", "settings": {"hair": False}})
        if not any(c["id"] == "hair" and c["value"] is False for c in result.get("controls", [])):
            raise RuntimeError("Native player did not confirm restored hair visibility.")
    if profile["colors"]:
        result = dispatch({"action": "configure", "colors": profile["colors"]})
        actual = result.get("appearance", {}).get("colors", {})
        if any(actual.get(key) != value for key, value in profile["colors"].items()):
            raise RuntimeError("Native player did not confirm profile colors; inspect before continuing.")


class SharedHead:
    MAX_CLIENTS = 32
    MAX_WAITING = 8
    QUEUE_SECONDS = 180

    def __init__(self, dispatch):
        self.dispatch = dispatch
        self.condition = threading.Condition()
        self.clients = {}
        self.queue = deque()
        self.active = None
        self.worker = None
        self.closed = False
        self.fault = None
        self.editing = False
        self.replacement = None

    @staticmethod
    def validate_client(client, token):
        if not isinstance(client, str) or not re.fullmatch(r"[0-9a-f]{32}", client):
            raise ValueError("Shared client must be this chat's UUID without hyphens.")
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            raise ValueError("Invalid private shared-client credential.")

    def _client(self, client, token):
        self.validate_client(client, token)
        member = self.clients.get(client)
        if member is None or not secrets.compare_digest(member["token"], token):
            raise ValueError("Shared client is not joined or its credential changed; explicitly join again.")
        return member

    def join(self, client, token):
        self.validate_client(client, token)
        with self.condition:
            if self.closed or self.fault:
                raise RuntimeError(self.fault or "Shared head is closing; no client joined.")
            if client in self.clients:
                self._client(client, token)
            else:
                if len(self.clients) >= self.MAX_CLIENTS:
                    raise BlockingIOError("Shared head already has 32 clients; unused clients must leave.")
                self.clients[client] = {"token": token, "job": None, "leaving": False,
                                        "profile": cosmetic_profile({}), "profileVersion": 0}
            if self.clients[client]["leaving"]:
                raise RuntimeError("This client is leaving; inspect completion before joining again.")
            return self._summary()

    def _summary(self):
        return {"shared": True, "clients": len(self.clients),
                "queued": len(self.queue), "active": self.active is not None,
                "closed": self.closed, "error": self.fault,
                "replacement": self._replacement_snapshot()}

    def _replacement_snapshot(self):
        return ({key: value for key, value in self.replacement.items()
                 if key in {"id", "state", "error"}} if self.replacement else None)

    def profile(self, client, token, value=None):
        normalized = cosmetic_profile(value) if value is not None else None
        with self.condition:
            member = self._client(client, token)
            if normalized is not None:
                if self.closed or self.fault or member["leaving"]:
                    raise RuntimeError(self.fault or "Shared head/client is closing; no profile saved.")
                member["profile"] = normalized
                member["profileVersion"] += 1
            return {"profile": json.loads(json.dumps(member["profile"])),
                    "profileVersion": member["profileVersion"], "applies": "next-new-request"}

    def edit(self, callback):
        with self.condition:
            if (self.closed or self.fault or self.active or self.queue or self.editing
                    or (self.replacement and self.replacement["state"] not in TERMINAL)):
                raise BlockingIOError("Shared head is busy; save a client profile for its next FIFO turn.")
            self.editing = True
        try:
            return callback()
        finally:
            with self.condition:
                self.editing = False
                self.condition.notify_all()

    def replace(self, client, token, identifier, options, callback):
        if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{32}", identifier):
            raise ValueError("Replacement ID must contain 32 lowercase hexadecimal characters.")
        fingerprint = json.dumps(options, sort_keys=True)
        with self.condition:
            self._client(client, token)
            previous = self.replacement
            if previous and previous["id"] == identifier:
                if previous["fingerprint"] != fingerprint:
                    raise ValueError("Replacement ID already belongs to different options.")
                return self._replacement_snapshot()
            if self.closed or self.fault or (previous and previous["state"] not in TERMINAL):
                raise RuntimeError(self.fault or "Head is closing or already being replaced; inspect it.")
            self.replacement = {"id": identifier, "state": "waiting", "fingerprint": fingerprint,
                                "callback": callback}
            self._start_worker()
            self.condition.notify_all()
            return self._replacement_snapshot()

    def _start_worker(self):
        if self.worker is None:
            self.worker = threading.Thread(target=self._work, daemon=True, name="verona-shared-speech")
            self.worker.start()

    def summary(self):
        with self.condition:
            return self._summary()

    def _snapshot(self, job):
        result = {key: value for key, value in job.items()
                  if key in {"id", "state", "error", "secondsToPlayback", "secondsTotal",
                             "cacheHit", "speechCacheHit", "profileVersion", "profileWarnings"}}
        pause = job.get("replacementPauseSeconds", 0)
        if job["state"] == "queued" and self.replacement and self.replacement["state"] == "replacing":
            pause += max(0, time.monotonic() - max(self.replacement["started"], job["accepted"]))
        result["replacementPauseSeconds"] = round(pause, 3)
        return result

    def status(self, client, token, identifier=None, seconds=0):
        if (isinstance(seconds, bool) or not isinstance(seconds, (float, int))
                or not math.isfinite(seconds) or not 0 <= seconds <= 10):
            raise ValueError("Shared wait must be between zero and ten seconds.")
        with self.condition:
            member = self._client(client, token)
            job = member["job"]
            if identifier is not None:
                if not job or job["id"] != identifier:
                    raise ValueError("Shared request is absent or replaced; it was not replayed.")
                previous = job["state"]
                self.condition.wait_for(
                    lambda: job["state"] != previous or job["state"] in TERMINAL
                    or self.closed, timeout=seconds)
            return {**self._summary(), "request": self._snapshot(job) if job else None}

    def submit(self, client, token, identifier, payload):
        if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{32}", identifier):
            raise ValueError("Request ID must contain 32 lowercase hexadecimal characters.")
        if (not isinstance(payload, dict)
                or set(payload) != {"text", "voice", "expression", "intensity", "gain", "mode"}):
            raise ValueError("Supply the shared speech fields exactly.")
        text = validate_text(payload["text"])
        voice, intensity = payload["voice"], payload["intensity"]
        if ((voice is not None and (not isinstance(voice, str) or len(voice) > 200))
                or not isinstance(payload["expression"], str) or payload["expression"] not in EXPRESSIONS
                or isinstance(intensity, bool) or not isinstance(intensity, (float, int))
                or not math.isfinite(intensity) or not 0 <= intensity <= .6
                or type(payload["gain"]) is not int or payload["gain"] not in (2, 4)
                or payload["mode"] not in ("face", "voice")):
            raise ValueError("Invalid bounded shared speech settings.")
        if payload["mode"] == "voice" and payload["expression"] != "neutral":
            raise ValueError("Voice-only mode does not apply facial emotion.")
        payload = {**payload, "text": text}
        fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        with self.condition:
            member = self._client(client, token)
            previous = member["job"]
            if previous and previous["id"] == identifier:
                if previous["fingerprint"] != fingerprint:
                    raise ValueError("Shared request ID already belongs to different speech.")
                return self._snapshot(previous)
            if self.closed or self.fault or member["leaving"]:
                raise RuntimeError(self.fault or "Shared client/head is closing; speech was not queued.")
            if previous and previous["state"] not in TERMINAL:
                raise BlockingIOError("This client already has an outstanding shared request.")
            if len(self.queue) >= self.MAX_WAITING:
                raise BlockingIOError("Shared speech queue is full (eight waiting); nothing was queued.")
            from .maintenance import ensure_available
            ensure_available()
            job = {"id": identifier, "nativeId": uuid.uuid4().hex, "client": client,
                   "state": "queued", "payload": dict(payload), "fingerprint": fingerprint,
                   "accepted": time.monotonic(), "cancel": False,
                   "profile": json.loads(json.dumps(member["profile"])),
                   "profileVersion": member["profileVersion"]}
            member["job"] = job
            self.queue.append(job)
            self._start_worker()
            self.condition.notify_all()
            return self._snapshot(job)

    def cancel(self, client, token, identifier):
        with self.condition:
            member = self._client(client, token)
            job = member["job"]
            if not job or job["id"] != identifier:
                raise ValueError("That request does not belong to this shared client.")
            if job["state"] == "queued":
                self.queue.remove(job)
                self._finish(job, "cancelled")
            elif job["state"] not in TERMINAL:
                job["cancel"] = True
                job["state"] = "cancelling"
            self.condition.notify_all()
            return self._snapshot(job)

    def leave(self, client, token):
        with self.condition:
            member = self._client(client, token)
            job = member["job"]
            if job and job["state"] not in TERMINAL:
                self.cancel(client, token, job["id"])
            member["leaving"] = True
            if not job or job["state"] in TERMINAL:
                del self.clients[client]
            return {"state": "leaving" if client in self.clients else "left",
                    "headClosed": False}

    def _finish(self, job, state, error=None):
        job["state"] = state
        job.pop("payload", None)
        job.pop("profile", None)
        if error:
            job["error"] = error
        member = self.clients.get(job["client"])
        if member and member["leaving"]:
            del self.clients[job["client"]]
        self.condition.notify_all()

    def _halt(self, error):
        self.fault = error
        while self.queue:
            self._finish(self.queue.popleft(), "failed", error)
        self.condition.notify_all()

    def _work(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.closed or self.fault or (not self.editing and (
                    self.queue or (self.replacement and self.replacement["state"] == "waiting"))))
                if self.closed or self.fault:
                    return
                operation = self.replacement if (
                    self.replacement and self.replacement["state"] == "waiting") else None
                if operation:
                    operation["state"] = "replacing"
                    operation["started"] = time.monotonic()
            if operation:
                started = operation["started"]
                try:
                    operation["callback"]()
                    with self.condition:
                        operation["state"] = "completed"
                        finished = time.monotonic()
                        for waiting in self.queue:
                            pause = finished - max(started, waiting["accepted"])
                            waiting["accepted"] += pause
                            waiting["replacementPauseSeconds"] = waiting.get("replacementPauseSeconds", 0) + pause
                except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
                    with self.condition:
                        operation.update(state="uncertain" if isinstance(error, AgentError) else "failed",
                                         error=str(error))
                        self._halt("Head replacement did not complete; inspect it. No speech was replayed.")
                finally:
                    with self.condition:
                        operation.pop("callback", None)
                        self.condition.notify_all()
                continue
            with self.condition:
                if self.closed or self.fault:
                    return
                if not self.queue or self.editing or (
                        self.replacement and self.replacement["state"] == "waiting"):
                    continue
                job = self.queue.popleft()
                self.active = job
                job["state"] = "preparing"
                self.condition.notify_all()
            try:
                self._play(job)
            except AgentError as error:
                with self.condition:
                    message = f"Shared transport failed ({error.code}); inspect before retry. No speech was replayed."
                    self._finish(job, "uncertain", message)
                    self._halt(message)
            except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
                with self.condition:
                    if job.get("dispatched") or job.get("profileStarted"):
                        message = "Shared speech/profile outcome is uncertain; inspect before retry. " + str(error)
                        self._finish(job, "uncertain", message)
                        self._halt(message)
                    else:
                        self._finish(job, "failed", str(error))
            finally:
                with self.condition:
                    self.active = None
                    self.condition.notify_all()

    def _play(self, job):
        deadline = job["accepted"] + self.QUEUE_SECONDS
        while True:
            with self.condition:
                if self.closed or job["cancel"]:
                    self._finish(job, "cancelled")
                    return
            status = self.dispatch({"action": "status"})
            if status.get("ready"):
                break
            if status.get("state") in {"failed", "disconnected", "closed", "unavailable"}:
                raise RuntimeError("Shared head failed before speech; inspect its manager card.")
            if time.monotonic() >= deadline:
                raise RuntimeError("Shared request expired while waiting for head readiness.")
            with self.condition:
                self.condition.wait(timeout=.1)
        with self.condition:
            if time.monotonic() >= deadline:
                self._finish(job, "failed", "Shared request expired in the queue; no speech started.")
                return
            if self.closed or job["cancel"]:
                self._finish(job, "cancelled")
                return
            profile = job["profile"]
            if status.get("appearance", {}).get("performanceMode") and "head-opacity" in profile["settings"]:
                profile = {**profile, "settings": {key: value for key, value in profile["settings"].items()
                                                 if key != "head-opacity"}}
                job["profileWarnings"] = ["Creation-time performance policy overrides profile opacity."]
            if (status.get("appearance", {}).get("performanceMode")
                    and profile["settings"].get("eye-glow-opacity") == "ignore"):
                job.setdefault("profileWarnings", []).append(
                    "Creation-time performance policy also controls eye opacity; ignore is retained but inactive.")
            job["profileStarted"] = bool(profile["settings"] or profile["colors"])
        if job["profileStarted"]:
            apply_profile(self.dispatch, profile)
        with self.condition:
            if self.closed or job["cancel"]:
                self._finish(job, "cancelled")
                return
            payload = job.pop("payload")
            job["dispatched"] = True
        status = self.dispatch({"action": "say", "id": job["nativeId"], **payload})
        cancel_sent = False
        while True:
            if status.get("id") != job["nativeId"]:
                raise AgentError("request-replaced", "Shared native request changed.")
            with self.condition:
                if status["state"] in TERMINAL:
                    for key in ("secondsToPlayback", "secondsTotal", "cacheHit", "speechCacheHit"):
                        if key in status:
                            job[key] = status[key]
                    self._finish(job, status["state"], status.get("error"))
                    return
                stopping = self.closed
                cancel = job["cancel"]
                job["state"] = "cancelling" if cancel or stopping else status["state"]
                self.condition.notify_all()
            if (cancel or stopping) and not cancel_sent:
                status = self.dispatch({"action": "cancel", "id": job["nativeId"]})
                cancel_sent = True
                cancel_deadline = time.monotonic() + 100
                continue
            if stopping or (cancel_sent and time.monotonic() >= cancel_deadline):
                raise AgentError("cancellation-unconfirmed", "Shared cancellation is not confirmed.")
            status = self.dispatch({"action": "wait", "id": job["nativeId"],
                                    "version": status["version"], "seconds": .5})

    def close(self):
        with self.condition:
            if self.replacement and self.replacement["state"] not in TERMINAL:
                raise BlockingIOError("Head replacement is in progress; inspect it before closing.")
            self.closed = True
            while self.queue:
                self._finish(self.queue.popleft(), "cancelled", "Shared head is closing.")
            self.condition.notify_all()
            worker = self.worker
        if worker:
            worker.join(timeout=5)
            if worker.is_alive():
                raise RuntimeError("Shared worker did not stop; inspect its owned head.")
