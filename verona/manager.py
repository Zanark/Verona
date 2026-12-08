"""One local control room for explicitly created, independent warm head sessions."""

from concurrent.futures import ThreadPoolExecutor
from collections import deque
import json
import math
import os
import secrets
from pathlib import Path
import subprocess
import sys
import threading
import time
import uuid
import webbrowser

from .agent import (AgentError, call, manager_path, private_descriptor, read_descriptor,
                    descriptor_process_state, recover_manager, session_path)
from .server import BRANDING_STATIC, CSP, Handler, LocalServer, MAX_BODY, State, WEB
from .session_config import MODELS, PROFILE_CONTROLS, appearance, colors_patch, cosmetic_profile, new_head_model
from .speech import installed_voices
from .local_voices import choose_session_voice
from .shared import SharedHead, apply_profile
from .audio_settings import read_settings, save_settings
from . import easter_settings
from .head_names import automatic_head_name


ROOT = Path(__file__).resolve().parents[1]


def existing_manager():
    """Explicit startup reuses a live manager or recovers only a proven dead owner."""
    path = manager_path()
    if not path.exists():
        return None
    descriptor = read_descriptor(path)
    try:
        status = call(descriptor, {"action": "status"}, timeout=2)
    except AgentError as error:
        if error.code not in {"connection-refused", "connect-timeout", "connect-failed"}:
            raise
        recover_manager()
        print("Recovered an exited owner's manager descriptor during explicit startup. "
              "Starting a new manager; no speech was retried.", file=sys.stderr, flush=True)
        return None
    if status.get("manager") is not True or status.get("ready") is not True:
        raise RuntimeError("Existing endpoint is not a ready Verona manager; descriptor retained.")
    return descriptor


class SessionManager:
    def __init__(self):
        self.lock = threading.Lock()
        self.children = {}
        self.closing = False
        self.voices = None
        self.shared_lock = threading.Lock()
        self.brokers = {}
        self.shared_keys = {}
        self.memberships = {}
        self.choices = {}
        self.events = None
        self.recommission = None
        self.resource_sampler = None
        self.previews = {}
        self.preview_lock = threading.Lock()
        self.performance_lock = threading.Lock()
        self.performance_result = None
        self.performance_at = float("-inf")

    def performance(self):
        with self.performance_lock:
            if self.performance_result and time.monotonic() - self.performance_at < 2:
                return self.performance_result
            result = self._performance()
            self.performance_result, self.performance_at = result, time.monotonic()
            return result

    def _performance(self):
        from .resources import ResourceSampler, process_identity
        roots, errors, support_errors = {"manager": process_identity(os.getpid())}, [], []
        coordinator = os.environ.get("VERONA_COORDINATOR_IDENTITY")
        if coordinator:
            from .resources import process_table
            try:
                identity = json.loads(coordinator)
                table = process_table()
                parent = table.get(os.getpid(), {}).get("parent")
                launcher = None
                if parent != identity["pid"]:
                    row = table.get(parent, {})
                    if (row.get("parent") != identity["pid"]
                            or row.get("name", "").lower() not in ("python.exe", "pythonw.exe")):
                        raise RuntimeError("Registered Manager coordinator ancestry changed; usage excluded.")
                    launcher = process_identity(parent)
                    if not identity["created"] <= launcher["created"] <= roots["manager"]["created"]:
                        raise RuntimeError("Manager launcher creation identity changed; usage excluded.")
                if process_identity(identity["pid"]) != identity:
                    raise RuntimeError("Registered Manager coordinator changed; its usage is excluded.")
                roots["support:coordinator"] = {**identity, "selfOnly": True}
                if launcher:
                    roots["support:manager-launcher"] = {**launcher, "selfOnly": True}
            except (OSError, RuntimeError) as error:
                support_errors.append(f"Refresh coordinator unavailable: {error}")
        with self.lock:
            if self.resource_sampler is None:
                self.resource_sampler = ResourceSampler()
            sampler = self.resource_sampler
            owned = dict(self.children)
        directory = session_path("inventory").parent
        names = {path.stem for path in directory.glob("*.json")} | owned.keys()
        if len(names) > 64:
            raise RuntimeError("Too many head records for bounded resource telemetry.")
        def identify(name):
            try:
                child = owned.get(name, {}).get("process")
                if child is not None:
                    if child.poll() is not None:
                        raise RuntimeError("Owned head exited; usage is unavailable.")
                    identity = process_identity(child.pid)
                    if child.poll() is not None:
                        raise RuntimeError("Owned head exited; usage is unavailable.")
                else:
                    descriptor = read_descriptor(session_path(name))
                    status = call(descriptor, {"action": "status"}, timeout=.8)
                    identity = status.get("processIdentity")
                    if (not isinstance(identity, dict) or set(identity) != {"pid", "created"}
                            or identity["pid"] != descriptor["pid"]
                            or type(identity["pid"]) is not int
                            or type(identity["created"]) is not int
                            or identity["created"] <= 0
                            or status.get("instance") != descriptor["instance"]):
                        raise RuntimeError("Head has no verified process identity; usage unavailable.")
                return name, identity, None
            except (OSError, RuntimeError, ValueError) as error:
                return name, None, str(error)
        with ThreadPoolExecutor(max_workers=8) as pool:
            for name, identity, error in pool.map(identify, sorted(names)):
                if error:
                    errors.append((name, error))
                elif any(root["pid"] == identity["pid"] for root in roots.values()):
                    errors.append((name, "Duplicate process root excluded; usage unavailable."))
                else:
                    roots["head:" + name] = identity
        return sampler.sample(roots, errors, support_errors)

    def performance_preview(self, name):
        if not isinstance(name, str):
            raise ValueError("Supply the head's session name.")
        session_path(name)
        descriptor = read_descriptor(session_path(name))
        with self.preview_lock:
            active = {path.stem for path in session_path("inventory").parent.glob("*.json")}
            self.previews = {key: value for key, value in self.previews.items() if key in active}
            if len(active) > 64:
                raise RuntimeError("Too many head records for bounded previews.")
            previous = self.previews.get(name)
            if (previous and previous["instance"] == descriptor["instance"]
                    and time.monotonic() - previous["at"] < 30):
                return previous["result"]
            result = self._head_call(name, {"action": "preview"}, timeout=5)
            if read_descriptor(session_path(name)) != descriptor:
                raise RuntimeError("Head owner changed; preview discarded.")
            self.previews[name] = {"instance": descriptor["instance"], "at": time.monotonic(),
                                   "result": result}
            return result

    def create(self, name, model, colors, voice=None, *, performance_mode=False,
               mouth_transparency=False, _shared_key=None):
        from .maintenance import ensure_available, ensure_head_allowed
        ensure_available()
        ensure_head_allowed(name)
        path = session_path(name)
        model = new_head_model(model)
        config = appearance(model, colors, name, performance_mode=performance_mode,
                            mouth_transparency=mouth_transparency)
        with self.lock:
            ensure_available()
            if self.closing:
                raise RuntimeError("Manager is closing; no head was created.")
            for old in [key for key, value in self.children.items()
                        if value["process"].poll() is not None]:
                del self.children[old]
            if path.exists() or (name in self.children and self.children[name]["process"].poll() is None):
                raise ValueError("That session already exists; choose another name or close it first.")
            if sum(value["process"].poll() is None for value in self.children.values()) >= 8:
                raise ValueError("This manager already owns eight warm heads; close one first.")
            if self.voices is None:
                self.voices = installed_voices()
            used_voices = set()
            directory = session_path("inventory").parent
            paths = list(directory.glob("*.json")) if directory.exists() else []
            if len(paths) > 64:
                raise RuntimeError("Too many session descriptors to verify unused voices.")
            exited_sessions = []
            for existing in paths:
                descriptor = read_descriptor(existing)
                try:
                    status = call(descriptor, {"action": "status"}, timeout=.8)
                except AgentError as error:
                    if (error.code not in {"connection-refused", "connect-timeout", "connect-failed"}
                            or descriptor_process_state(descriptor["pid"]) != "exited"):
                        raise
                    exited_sessions.append(existing.stem)
                    print(f"Exited session {existing.stem} cannot reserve a voice; "
                          "its unavailable inventory row and descriptor are retained.",
                          file=sys.stderr, flush=True)
                    continue
                selected = status.get("voice") or next(
                    (c["value"] for c in status.get("controls", []) if c["id"] == "voice"), None)
                owned = self.children.get(existing.stem)
                if not isinstance(selected, str) or not selected:
                    if owned and not status.get("ready"):
                        continue
                    raise RuntimeError("An existing head omitted its voice; inspect it before creating another.")
                used_voices.add(selected)
                used_voices.update(status.get("reservedVoices", []))
                if owned and status.get("ready"):
                    owned["voice"] = selected
            used_voices.update(record["voice"] for record in self.children.values()
                               if record["process"].poll() is None)
            voice = choose_session_voice(self.voices, used_voices, voice)
            args = [sys.executable, "-m", "verona.agent", "host", "--session", name, "--model", model]
            args.extend(["--voice", voice])
            if performance_mode:
                args.append("--performance-mode")
            if mouth_transparency:
                args.append("--mouth-transparency")
            for key, value in config["colors"].items():
                if value is not None:
                    args.extend([f"--{key}-color", value])
            env = {key: os.environ[key] for key in
                   ("SystemRoot","SystemDrive","ProgramData","ALLUSERSPROFILE","WINDIR",
                    "TEMP","TMP","USERPROFILE","APPDATA","LOCALAPPDATA","PATH")
                   if key in os.environ}
            env.update(OPENBLAS_NUM_THREADS="2", OMP_NUM_THREADS="2")
            used = {value["slot"] for value in self.children.values() if value["process"].poll() is None}
            slot = next(index for index in range(8) if index not in used)
            env["VERONA_HEAD_SLOT"] = str(slot)
            env["VERONA_MANAGER_PID"] = str(os.getpid())
            if os.environ.get("VERONA_RECOMMISSION_ID"):
                env["VERONA_RECOMMISSION_ID"] = os.environ["VERONA_RECOMMISSION_ID"]
            if _shared_key is not None:
                env["VERONA_SHARED_KEY"] = _shared_key
            child = subprocess.Popen(args, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", errors="replace",
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            record = {"process": child, "appearance": config, "messages": deque(maxlen=6),
                      "slot": slot, "voice": voice, "sharedKey": _shared_key}
            self.children[name] = record

            def read_output():
                try:
                    for line in child.stdout:
                        with self.lock:
                            record["messages"].append(line.strip()[:400])
                finally:
                    child.stdout.close()
            threading.Thread(target=read_output, daemon=True).start()
        return {"session": name, "state": "starting", "appearance": config, "voice": voice,
                **({"exitedSessions": exited_sessions} if exited_sessions else {})}

    def _head_call(self, name, request, *, timeout=5):
        with self.lock:
            owned = self.children.get(name)
            key = self.shared_keys.get(name) or (owned.get("sharedKey") if owned else None)
        return call(read_descriptor(session_path(name)),
                    {**request, **({"sharedKey": key} if key else {})}, timeout=timeout)

    def _broker_call(self, name, request):
        if request["action"] == "status":
            return self.inspect(name)
        if request["action"] == "configure":
            return self._head_call(name, request, timeout=20)
        return self._head_call(name, request)

    def _profile(self, name, broker, client, token, value):
        profile = cosmetic_profile(value)
        controls = {c["id"]: c for c in self.inspect(name).get("controls", [])}
        for key, setting in profile["settings"].items():
            control = controls.get(key)
            if control is None:
                raise ValueError(f"Control {key} is unavailable; inspect the ready head first.")
            if control["type"] == "checkbox":
                valid = type(setting) is bool
            elif control["type"] == "select-one":
                valid = isinstance(setting, str) and any(
                    o["value"] == setting and not o.get("disabled") for o in control["options"])
            else:
                try:
                    number = float(setting) if isinstance(setting, str) else float("nan")
                    valid = (math.isfinite(number)
                             and (not control.get("min") or number >= float(control["min"]))
                             and (not control.get("max") or number <= float(control["max"])))
                    step = control.get("step")
                    if valid and step and step != "any":
                        ticks = (number - float(control.get("min") or 0)) / float(step)
                        valid = math.isclose(ticks, round(ticks), abs_tol=1e-7)
                except ValueError:
                    valid = False
            if not valid:
                raise ValueError(f"Invalid {key} profile value; follow its actual control schema.")
        result = broker.profile(client, token, profile)
        if self.events is not None:
            self.events.profile(client, result["profile"], result["profileVersion"])
        return result

    def _replace_notifying(self, name, options, identifier):
        before = read_descriptor(session_path(name))["instance"] if self.events else None
        try:
            self._replace_head(name, options)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError):
            if self.events:
                self.events.publish(name, before, "refresh-failed", identifier)
            raise
        if self.events:
            self.events.publish(name, before, "recommissioned", identifier,
                                after=read_descriptor(session_path(name))["instance"])

    def _replace_head(self, name, options):
        from .maintenance import ensure_available, ensure_head_allowed
        ensure_available()
        ensure_head_allowed(name)
        if self.closing:
            raise RuntimeError("Manager is closing; no replacement started.")
        path = session_path(name)
        descriptor = read_descriptor(path)
        status = call(descriptor, {"action": "status"}, timeout=2)
        key = self.shared_keys[name]
        if (not status.get("ready") or status.get("sharing") is not True
                or status.get("voiceOwnership") != 1
                or status.get("appearancePending")
                or status.get("state") not in {"idle", "completed", "cancelled"}):
            raise RuntimeError("Replacement requires a confirmed ready, idle shared head.")
        config = status["appearance"]
        target = appearance(options.get("model", config["model"]), config["colors"], name,
                            performance_mode=options.get("performanceMode", config["performanceMode"]),
                            mouth_transparency=options.get("mouthTransparency", config["mouthTransparency"]))
        saved = {"colors": config["colors"], "settings": {
            c["id"]: c["value"] for c in status.get("controls", [])
            if not c.get("disabled") and c["id"] not in
            {"voice", "performance-mode", "mouth-transparency"}}}
        voice = status["voice"]
        if read_descriptor(path) != descriptor:
            raise RuntimeError("Head descriptor changed before replacement; no head was closed.")
        result = call(descriptor, {"action": "close", "sharedKey": key}, timeout=5)
        if result.get("state") != "closing":
            raise AgentError("close-unconfirmed", "Head close was not confirmed; inspect replacement, never replay.")
        deadline = time.monotonic() + 30
        while True:
            try:
                current_descriptor = read_descriptor(path)
            except AgentError as error:
                if error.code != "descriptor-absent":
                    raise
                current_descriptor = None
            if current_descriptor is not None and current_descriptor != descriptor:
                raise RuntimeError("Descriptor ownership changed; replacement stopped without removing it.")
            with self.lock:
                old = self.children.get(name)
            exited = (descriptor_process_state(descriptor["pid"]) == "exited"
                      and (old is None or old["process"].poll() is not None))
            if exited and current_descriptor is None:
                break
            if time.monotonic() >= deadline:
                raise RuntimeError("Old head exit/removal is not confirmed; no replacement was launched.")
            time.sleep(.1)
        if self.closing:
            raise RuntimeError("Manager closed during replacement; no head was recreated.")
        self.create(name, target["model"], target["colors"], voice,
                    performance_mode=target["performanceMode"],
                    mouth_transparency=target["mouthTransparency"], _shared_key=key)
        deadline = time.monotonic() + 90
        while True:
            if self.closing:
                raise RuntimeError("Manager closed during replacement startup.")
            current = self.inspect(name)
            if current.get("ready"):
                break
            if current.get("state") in {"failed", "closed", "unavailable", "disconnected"}:
                raise RuntimeError("Replacement head failed to become ready; inspect its manager card.")
            if time.monotonic() >= deadline:
                raise RuntimeError("Replacement startup exceeded 90 seconds; inspect, never launch another.")
            time.sleep(.1)
        if target["performanceMode"]:
            saved["settings"].pop("head-opacity", None)
        apply_profile(lambda request: self._broker_call(name, request), saved, restore=True)

    def _new_shared_head(self, options):
        from .maintenance import retired_names
        directory = session_path("inventory").parent
        occupied = {path.stem.casefold() for path in directory.glob("*.json")}
        occupied.update(retired_names())
        with self.lock:
            occupied.update(name.casefold() for name, child in self.children.items()
                            if child["process"].poll() is None)
        name = automatic_head_name(occupied)
        config = appearance(new_head_model(options.get("model", "random")), options.get("colors", {}),
                            name, performance_mode=options.get("performanceMode", False),
                            mouth_transparency=options.get("mouthTransparency", False))
        key = secrets.token_urlsafe(32)
        self.create(name, config["model"], config["colors"], options.get("voice"),
                    performance_mode=config["performanceMode"],
                    mouth_transparency=config["mouthTransparency"], _shared_key=key)
        self.shared_keys[name] = key
        self.brokers[name] = SharedHead(lambda request: self._broker_call(name, request))
        return name

    def _bind(self, client, token, name, options):
        from .maintenance import ensure_available, ensure_head_allowed
        ensure_available()
        ensure_head_allowed(name)
        session_path(name)
        if self.memberships.get(client) not in (None, name):
            raise ValueError("Leave the current head before choosing another.")
        if name not in self.brokers:
            if options:
                raise ValueError("Existing heads keep their choices; join without creation overrides.")
            status = self.inspect(name)
            if status.get("sharing") and name not in self.shared_keys:
                raise RuntimeError("Head belongs to another or lost broker; coordinate its owner, not a takeover.")
            if not status.get("ready") or type(status.get("sharing")) is not bool:
                raise RuntimeError("Existing head must be ready and support sharing; do not restart it automatically.")
            if status.get("voiceOwnership") != 1:
                raise RuntimeError("Existing head predates exclusive Kokoro voices; coordinate its explicit "
                                   "close/upgrade. No head was restarted or substituted.")
            self.shared_keys.setdefault(name, secrets.token_urlsafe(32))
            result = self._head_call(name, {"action": "share", "brokerKey": self.shared_keys[name]})
            if result.get("state") != "shared":
                raise RuntimeError("Native head did not confirm speech ownership; inspect before retry.")
            self.brokers[name] = SharedHead(lambda request: self._broker_call(name, request))
        elif options:
            raise ValueError("Existing heads keep their choices; join without creation overrides.")
        sharing = self.brokers[name].join(client, token)
        self.memberships[client] = name
        lifecycle = None
        if self.events is not None:
            profile = self.brokers[name].profile(client, token)
            lifecycle = self.events.attach({"client": client, "clientToken": token}, name,
                                           profile["profile"], version=profile["profileVersion"])
        return {"session": name, "sharing": sharing, "head": self.inspect(name),
                **({"lifecycle": lifecycle} if lifecycle else {})}

    def join(self, client, token, options, name=None, new=False):
        SharedHead.validate_client(client, token)
        if type(new) is not bool or (name is not None and not isinstance(name, str)):
            raise ValueError("Choose a named head or an explicit new-head boolean.")
        if not isinstance(options, dict) or set(options) - {
                "model", "colors", "voice", "performanceMode", "mouthTransparency"}:
            raise ValueError("Invalid shared creation options.")
        with self.shared_lock:
            if self.closing:
                raise RuntimeError("Manager is closing; no head was joined.")
            choice = self.choices.get(client)
            if choice and not secrets.compare_digest(choice["token"], token):
                raise ValueError("Pending head choice belongs to a different private credential.")
            current = self.memberships.get(client)
            if current:
                if new or (name and name != current):
                    raise ValueError("Leave the current head before choosing another.")
                return self._bind(client, token, current, {})
            if name is not None:
                if new:
                    raise ValueError("Choose an existing head or a new one, not both.")
                result = self._bind(client, token, name, options)
                self.choices.pop(client, None)
                return result
            if choice:
                if new:
                    raise ValueError("A head choice is pending; cancel it before requesting a new head.")
                if options != choice["options"]:
                    raise ValueError("Creation options changed during head choice; cancel before changing them.")
                if not secrets.compare_digest(choice["token"], token):
                    raise ValueError("Private selection credential changed.")
                if options != choice["options"] or new:
                    raise ValueError("A head choice is already pending; cancel it before changing options.")
                if choice.get("error"):
                    raise RuntimeError(choice["error"])
                if time.monotonic() < choice["deadline"]:
                    return self._choice_snapshot(choice)
                name = self._new_shared_head(options)
                del self.choices[client]
                return self._bind(client, token, name, {})
            heads = [head for head in self.list() if not head.get("exited")]
            if new or not heads:
                name = self._new_shared_head(options)
                return self._bind(client, token, name, {})
            if len(self.choices) >= 32:
                raise BlockingIOError("Too many pending head choices; cancel an unused request.")
            choice = {"client": client, "token": token, "options": options,
                      "deadline": time.monotonic() + 120, "choice": uuid.uuid4().hex}
            self.choices[client] = choice
            return self._choice_snapshot(choice)

    @staticmethod
    def _choice_snapshot(choice):
        return {"state": "choosing", "choice": choice["choice"],
                "secondsRemaining": max(0, round(choice["deadline"] - time.monotonic())),
                "client": choice["client"]}

    def choose(self, identifier, name):
        if name is not None and not isinstance(name, str):
            raise ValueError("Choose an existing head name or null for a new head.")
        with self.shared_lock:
            if self.closing:
                raise RuntimeError("Manager is closing; no head was selected.")
            entry = next((value for value in self.choices.values() if value["choice"] == identifier), None)
            if entry is None:
                raise ValueError("Head choice expired, completed or was cancelled; refresh.")
            if time.monotonic() >= entry["deadline"]:
                raise ValueError("The two-minute choice window expired; the requesting client creates a new head.")
            if name is None:
                name = self._new_shared_head(entry["options"])
                options = {}
            else:
                options = {}
            result = self._bind(entry["client"], entry["token"], name, options)
            del self.choices[entry["client"]]
            return result

    def inspect(self, name):
        path = session_path(name)
        descriptor = None
        with self.lock:
            owned = self.children.get(name)
            code = owned["process"].poll() if owned else None
            config = owned["appearance"] if owned else None
            error = " | ".join(owned["messages"]) if owned else ""
        if not path.exists():
            return {"session": name, "state": "starting" if owned and code is None else
                    "closed" if code == 0 else "failed",
                    "appearance": config, "owned": bool(owned),
                    "voice": owned["voice"] if owned else None,
                    **({"error": error or "No live session descriptor."} if code not in (None, 0) else {})}
        try:
            descriptor = read_descriptor(path)
            result = call(descriptor, {"action": "status"}, timeout=.8)
            return {**result, "session": name, "owned": bool(owned),
                    **({"sharing": self.brokers[name].summary()}
                       if name in self.brokers else {})}
        except (OSError, RuntimeError, ValueError, KeyError) as failure:
            exited = (isinstance(failure, AgentError) and descriptor is not None
                      and failure.code in {"connection-refused", "connect-timeout", "connect-failed"}
                      and descriptor_process_state(descriptor["pid"]) == "exited")
            return {"session": name, "state": "unavailable", "owned": bool(owned),
                    "appearance": config, "error": str(failure), "exited": exited}

    def list(self):
        directory = session_path("inventory").parent
        names = {path.stem for path in directory.glob("*.json")} if directory.exists() else set()
        with self.lock:
            names.update(name for name, value in self.children.items()
                         if value["process"].poll() != 0)
        if len(names) > 64:
            raise RuntimeError("More than 64 session records; inspect stale descriptors explicitly.")
        with ThreadPoolExecutor(max_workers=8) as pool:
            return [{key: value for key, value in row.items() if key != "controls"}
                    for row in pool.map(self.inspect, sorted(names))]

    def command(self, value):
        if not isinstance(value, dict):
            raise ValueError("Supply one manager action.")
        action = value.get("action")
        planned_close = (self.recommission is not None and action == "close"
                         and value.get("maintenanceOperation") == self.recommission)
        planned_shutdown = (self.recommission is not None and action == "shutdown"
                           and value.get("maintenanceOperation") == self.recommission)
        if planned_close or planned_shutdown:
            value = {key: item for key, item in value.items() if key != "maintenanceOperation"}
        if self.recommission and action not in {
                "status", "list", "inspect", "shared-status", "shared-stop", "leave", "close", "shutdown"}:
            raise RuntimeError("Manager recommission is prepared; no new work was accepted.")
        from .maintenance import maintenance_path
        if (maintenance_path().exists() and os.environ.get("VERONA_RECOMMISSION_ID")
                and json.loads(maintenance_path().read_bytes()).get("owner") == os.environ["VERONA_RECOMMISSION_ID"]):
            value = dict(value)
            authority = value.pop("maintenanceOperation", None)
            if authority not in (None, os.environ["VERONA_RECOMMISSION_ID"]):
                raise RuntimeError("Recommission operation changed; no action was accepted.")
            if action not in {"status", "list", "inspect", "global-audio", "easter-eggs"} or "settings" in value:
                if authority != os.environ["VERONA_RECOMMISSION_ID"]:
                    raise RuntimeError("Manager is restoring a planned recommission; no new work was accepted.")
        if action == "prepare-recommission":
            if set(value) != {"action", "id"} or self.events is None:
                raise ValueError("Supply the exact recommission operation.")
            from .recommission import prepare
            with self.shared_lock:
                result = prepare(self.events.descriptor, lambda: [
                    self.inspect(row["session"]) for row in self.list()], value["id"])
                self.recommission = value["id"]
                return result
        if action == "restore-membership":
            if (set(value) != {"action", "session", "member"}
                    or not os.environ.get("VERONA_RECOMMISSION_ID")
                    or not maintenance_path().exists() or self.events is None):
                raise ValueError("Membership restoration requires the prepared maintenance operation.")
            member = value["member"]
            SharedHead.validate_client(member["client"], member["clientToken"])
            with self.shared_lock:
                if member["client"] in self.memberships:
                    raise RuntimeError("Membership already exists; inspect without replaying restoration.")
                name = value["session"]
                result = self._bind(member["client"], member["clientToken"], name, {})
                self._profile(name, self.brokers[name], member["client"], member["clientToken"], member["profile"])
                with self.brokers[name].condition:
                    self.brokers[name].clients[member["client"]]["profileVersion"] = member["profileVersion"]
                self.events.attach({"client": member["client"], "clientToken": member["clientToken"]},
                                   name, member["profile"], saved=member)
                return {"restored": True, "session": result["session"]}
        if action == "easter-eggs":
            if set(value) not in ({"action"}, {"action", "settings"}):
                raise ValueError("Invalid universal interaction action fields.")
            if "settings" in value:
                from .maintenance import ensure_available
                ensure_available()
            with self.lock:
                if self.closing:
                    raise RuntimeError("Manager is closing; no interaction setting was changed.")
                settings = (easter_settings.save_settings(value["settings"])
                            if "settings" in value else easter_settings.read_settings())
            return {"easterEggSettings": settings}
        if action == "global-audio":
            if set(value) not in ({"action"}, {"action", "settings"}):
                raise ValueError("Invalid global audio action fields.")
            if "settings" in value:
                from .maintenance import ensure_available
                ensure_available()
            with self.lock:
                if self.closing:
                    raise RuntimeError("Manager is closing; no global audio setting was changed.")
                settings = save_settings(value["settings"]) if "settings" in value else read_settings()
            return {"audioSettings": settings}
        if (action in ("join", "shared-say", "shared-recreate", "choose", "create",
                       "configure", "settings", "say")
                or (action == "shared-profile" and "profile" in value)):
            from .maintenance import ensure_available
            ensure_available()
        if action in ("join", "shared-status", "shared-say", "shared-stop", "shared-profile",
                      "shared-recreate", "shared-event-ack", "leave"):
            required = {"action", "client", "clientToken"}
            required |= {"options"} if action == "join" else {"id", "speech"} if action == "shared-say" else (
                {"id"} if action == "shared-stop" else
                {"id", "options", "confirmed"} if action == "shared-recreate" else
                {"event"} if action == "shared-event-ack" else set())
            optional = ({"id", "seconds"} if action == "shared-status" else
                        {"session", "new"} if action == "join" else
                        {"profile"} if action == "shared-profile" else set())
            if not required <= set(value) or set(value) - required - optional:
                raise ValueError("Invalid shared manager action fields.")
            client, token = value["client"], value["clientToken"]
            if action == "join":
                return self.join(client, token, value["options"], value.get("session"), value.get("new", False))
            name = self.memberships.get(client)
            if action == "leave" and name is None:
                with self.shared_lock:
                    choice = self.choices.get(client)
                    if not choice or not secrets.compare_digest(choice["token"], token):
                        raise ValueError("Client has no matching pending head choice.")
                    del self.choices[client]
                return {"state": "left", "headClosed": False}
            shared = self.brokers.get(name)
            if shared is None:
                raise RuntimeError("No shared head is joined; explicitly join before submitting speech.")
            if action == "shared-status":
                result = shared.status(client, token, value.get("id"), value.get("seconds", 0))
                lifecycle = None
                if self.events:
                    profile = shared.profile(client, token)
                    lifecycle = self.events.attach({"client": client, "clientToken": token}, name,
                                                   profile["profile"], version=profile["profileVersion"])
                return {"session": name, **result, **({"lifecycle": lifecycle} if lifecycle else {})}
            if action == "shared-profile":
                if "profile" in value:
                    return self._profile(name, shared, client, token, value["profile"])
                return shared.profile(client, token)
            if action == "shared-event-ack":
                if self.events is None:
                    raise RuntimeError("This Manager does not provide automatic lifecycle enrollment.")
                shared.profile(client, token)
                return self.events.acknowledge(client, value["event"])
            if action == "shared-recreate":
                options = value["options"]
                if (value["confirmed"] is not True or not isinstance(options, dict) or not options
                        or set(options) - {"model", "performanceMode", "mouthTransparency"}):
                    raise ValueError("Explicit permission and creation-only replacement options are required.")
                appearance(options.get("model", "claire"), performance_mode=options.get("performanceMode", False),
                           mouth_transparency=options.get("mouthTransparency", False))
                options = dict(options)
                return shared.replace(client, token, value["id"], options,
                                      lambda: self._replace_notifying(name, options, value["id"]))
            if action == "shared-say":
                return shared.submit(client, token, value["id"], value["speech"])
            if action == "shared-stop":
                return shared.cancel(client, token, value["id"])
            shared.profile(client, token)
            if self.events:
                self.events.publish(name, read_descriptor(session_path(name))["instance"],
                                    "left", uuid.uuid4().hex, client=client)
            result = shared.leave(client, token)
            self.memberships.pop(client, None)
            return result
        allowed = {"status": {"action"}, "list": {"action"}, "shutdown": {"action"},
                   "performance": {"action"}, "performance-preview": {"action", "session"},
                   "inspect": {"action","session"}, "choose": {"action", "choice", "session"},
                   "create": {"action","session","colors"},
                   "configure": {"action","session","colors"},
                   "settings": {"action","session","settings"}, "close": {"action","session"},
                   "cancel": {"action","session","id"},
                   "say": {"action","session","text","voice","expression","intensity","gain","mode"}}
        required = allowed.get(action)
        optional = {"model", "voice", "performanceMode", "mouthTransparency"} if action == "create" else set()
        if required is None or not required <= set(value) or set(value) - required - optional:
            raise ValueError("Invalid manager action fields.")
        if action == "status":
            return {"ready": True, "manager": True,
                    "voiceProvider": "kokoro", "voiceOwnership": 1,
                    "sharedProfiles": 1, "sharedReplacement": 1, "globalAudioSettings": 1, "easterEggSettings": 1,
                    "lifecycleEvents": 1 if self.events else 0,
                    "joinSubscriptions": 1 if self.events else 0, "performanceTelemetry": 1,
                    "profileControls": sorted(PROFILE_CONTROLS)}
        if action == "performance":
            return self.performance()
        if action == "performance-preview":
            return self.performance_preview(value["session"])
        if action == "list":
            from .maintenance import retired_names
            with self.shared_lock:
                choices = [self._choice_snapshot(choice) for choice in self.choices.values()]
            return {"sessions": self.list(), "models": MODELS, "choices": choices,
                    "globalAudioSettings": 1, "easterEggSettings": 1,
                    "retiredHeads": sorted(retired_names())}
        if action == "choose":
            return self.choose(value["choice"], value["session"])
        if action == "inspect":
            return self.inspect(value["session"])
        if action == "create":
            return self.create(value["session"], value.get("model", "random"), colors_patch(value["colors"]),
                               value.get("voice"), performance_mode=value.get("performanceMode", False),
                               mouth_transparency=value.get("mouthTransparency", False))
        if action == "shutdown":
            if self.recommission and not planned_shutdown:
                from .recommission import cancel_head
                for name in self.brokers.keys() | self.children.keys():
                    cancel_head(self.recommission, name)
            return {"state": "closing"}
        name = value["session"]
        if action == "close" and self.recommission and not planned_close:
            from .recommission import cancel_head
            cancel_head(self.recommission, name)
        if name in self.shared_keys:
            if action in ("say", "cancel"):
                raise ValueError("Shared speech uses joined client commands; this prevents cross-chat interruption.")
            if action == "close":
                with self.shared_lock:
                    before = read_descriptor(session_path(name))["instance"] if self.events else None
                    if name in self.brokers:
                        self.brokers[name].close()
                    result = self._head_call(name, {"action": "close"})
                    if result.get("state") != "closing":
                        raise RuntimeError("Shared head did not acknowledge close; inspect before joining again.")
                    if self.events and not planned_close:
                        self.events.publish(name, before, "closed", uuid.uuid4().hex)
                    self.brokers.pop(name, None)
                    self.shared_keys.pop(name, None)
                    self.memberships = {client: head for client, head in self.memberships.items() if head != name}
                    return result
        request = {key: item for key, item in value.items() if key != "session"}
        if action == "settings":
            request["action"] = "configure"
        elif action == "say":
            request["id"] = uuid.uuid4().hex
        if action in ("configure", "settings") and name in self.brokers:
            return self.brokers[name].edit(lambda: self._head_call(name, request, timeout=20))
        return self._head_call(name, request, timeout=20)

    def close(self):
        errors = []
        with self.shared_lock:
            with self.lock:
                self.closing = True
            brokers = list(self.brokers.items())
        for name, broker in brokers:
            try:
                if self.events and not self.recommission:
                    self.events.publish(name, read_descriptor(session_path(name))["instance"],
                                        "closed", uuid.uuid4().hex)
                broker.close()
                if name not in self.children:
                    self._head_call(name, {"action": "unshare"})
            except (OSError, RuntimeError, ValueError) as error:
                errors.append(str(error))
        with self.lock:
            self.closing = True
            children = list(self.children.items())
        for name, record in children:
            child = record["process"]
            deadline = time.monotonic() + 30
            requested = False
            while child.poll() is None and time.monotonic() < deadline:
                path = session_path(name)
                if path.exists() and not requested:
                    try:
                        self._head_call(name, {"action": "close"}, timeout=2)
                        requested = True
                    except (OSError, RuntimeError, ValueError) as error:
                        record["closeError"] = str(error)
                time.sleep(.1)
            if child.poll() is None:
                errors.append(f"{name}: owned head did not close; inspect its live descriptor.")
        if errors:
            raise RuntimeError(" ".join(errors))


class ManagerHandler(Handler):
    content_security_policy = CSP.replace("img-src 'self';", "img-src 'self' data:;")

    def do_GET(self):
        if not self.guard():
            return
        static = {**BRANDING_STATIC, "/": ("manager.html", "text/html; charset=utf-8"),
                  "/manager.js": ("manager.js", "text/javascript; charset=utf-8"),
                  "/manager.css": ("manager.css", "text/css; charset=utf-8")}
        if self.path in static:
            name, kind = static[self.path]
            self.reply(200, (WEB / name).read_bytes(), kind)
        else:
            self.json_reply(404, {"error": "Manager route not found."})

    def do_POST(self):
        if not self.guard(authenticated=True):
            return
        if self.path != "/api/agent":
            self.json_reply(404, {"error": "Manager route not found."})
            return
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or not lengths[0].isdigit() or not 0 < int(lengths[0]) <= MAX_BODY:
                raise ValueError("Supply one bounded JSON request.")
            if self.headers.get("Transfer-Encoding") is not None:
                raise ValueError("Transfer encoding is not supported.")
            value = json.loads(self.rfile.read(int(lengths[0])))
            if self.server.state.stop.is_set():
                raise RuntimeError("Manager is closing; no new action was accepted.")
            result = self.server.manager.command(value)
            self.json_reply(200, result)
            if value["action"] == "shutdown":
                self.server.state.stop.set()
        except BlockingIOError as error:
            self.json_reply(409, {"error": str(error)})
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
            self.json_reply(400, {"error": str(error)})


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    from .maintenance import ensure_available
    ensure_available()
    if os.environ.get("VERONA_RECOMMISSION_ID"):
        from .recommission import validate_bootstrap
        validate_bootstrap(os.environ["VERONA_RECOMMISSION_ID"])
    path = manager_path()
    descriptor = existing_manager()
    if descriptor is not None:
        if not args.no_open and not webbrowser.open(
                f"http://127.0.0.1:{descriptor['port']}/#{descriptor['token']}"):
            raise RuntimeError("Could not open the existing manager.")
        return
    state = State(None, [])
    server = LocalServer(0, state)
    server.RequestHandlerClass = ManagerHandler
    server.manager = SessionManager()
    descriptor = {"version":1,"port":server.server_port,"token":state.token,
                  "pid":os.getpid(),"instance":uuid.uuid4().hex}
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05})
    try:
        private_descriptor(path, descriptor)
        from .head_events import HeadEvents
        server.manager.events = HeadEvents(descriptor)
        thread.start()
        print("Verona session manager ready. Use its GUI to create heads; Ctrl+C or Exit stops owned heads.", flush=True)
        if not args.no_open and not webbrowser.open(server.url):
            raise RuntimeError("Could not open the manager browser.")
        while not state.stop.wait(.2):
            pass
    except KeyboardInterrupt:
        print("Closing manager-owned heads.", flush=True)
    finally:
        state.stop.set()
        try:
            server.manager.close()
        finally:
            if thread.is_alive():
                server.shutdown()
            server.server_close()
            if thread.ident:
                thread.join(timeout=10)
            if path.exists():
                if read_descriptor(path)["instance"] != descriptor["instance"]:
                    raise RuntimeError("Manager ownership changed; descriptor retained.")
                path.unlink()


if __name__ == "__main__":
    main()
