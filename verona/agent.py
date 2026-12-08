"""Explicit, stdin-driven agent speech. Clients import only the standard library."""

import argparse
import http.client
import json
import math
import os
from pathlib import Path
import re
import secrets
import sys
import time
import uuid


class AgentError(RuntimeError):
    """A capability-safe client diagnostic with a stable machine-readable code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def session_path(name: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", name):
        raise ValueError("Session must be 1-48 letters, digits, underscores or hyphens.")
    return Path(os.environ["LOCALAPPDATA"]) / "Verona" / "agent" / f"{name}.json"


def manager_path() -> Path:
    return session_path("inventory").parent.parent / "manager.json"


def shared_client(client: str, *, create=False) -> dict:
    if not re.fullmatch(r"[0-9a-f]{32}", client):
        raise ValueError("Shared client must be this chat's UUID without hyphens.")
    path = manager_path().parent / "clients" / f"{client}.json"
    if create and not path.exists():
        try:
            private_descriptor(path, {"client": client, "token": secrets.token_urlsafe(32)})
        except FileExistsError:
            pass
    try:
        with path.open("rb") as stream:
            raw = stream.read(2049)
        if len(raw) > 2048:
            raise ValueError()
        value = json.loads(raw)
        if (not isinstance(value, dict) or set(value) != {"client", "token"}
                or value["client"] != client or not isinstance(value["token"], str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{43}", value["token"])):
            raise ValueError()
    except FileNotFoundError as error:
        raise AgentError("client-absent", "No private shared client; explicitly join first.") from error
    except (ValueError, UnicodeError) as error:
        raise AgentError("client-invalid", "Invalid private shared client; retained without printing contents.") from error
    return {"client": client, "clientToken": value["token"]}


def private_descriptor(path: Path, data: dict) -> None:
    """Create, never replace, a descriptor readable only by this Windows user/System."""
    raw = json.dumps(data).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
            stream.write(raw)
        return
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    security = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    security.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    security.GetTokenInformation.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    security.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    security.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    token, size = wintypes.HANDLE(), wintypes.DWORD()
    sid, descriptor = wintypes.LPWSTR(), ctypes.c_void_p()
    if not security.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        security.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
        buffer = ctypes.create_string_buffer(size.value)
        if not security.GetTokenInformation(token, 1, buffer, size, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not security.ConvertSidToStringSidW(
                ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.byref(sid)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not security.ConvertStringSecurityDescriptorToSecurityDescriptorW(
                f"D:P(A;;FA;;;SY)(A;;FA;;;{sid.value})", 1, ctypes.byref(descriptor), None):
            raise ctypes.WinError(ctypes.get_last_error())

        class Attributes(ctypes.Structure):
            _fields_ = [("length", wintypes.DWORD), ("descriptor", ctypes.c_void_p),
                        ("inherit", wintypes.BOOL)]

        attributes = Attributes(ctypes.sizeof(Attributes), descriptor, False)
        kernel.CreateFileW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(Attributes),
            wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.WriteFile.argtypes = [
            wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
            ctypes.c_void_p]
        handle = kernel.CreateFileW(str(path), 0x40000000, 0, ctypes.byref(attributes), 1, 0x80, None)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            written = wintypes.DWORD()
            if not kernel.WriteFile(handle, raw, len(raw), ctypes.byref(written), None):
                raise ctypes.WinError(ctypes.get_last_error())
            if written.value != len(raw):
                raise OSError("Agent session descriptor was not completely written.")
        finally:
            kernel.CloseHandle(handle)
    finally:
        kernel.CloseHandle(token)
        if sid:
            kernel.LocalFree(ctypes.cast(sid, ctypes.c_void_p))
        if descriptor:
            kernel.LocalFree(descriptor)


def read_descriptor(path: Path) -> dict:
    try:
        with path.open("rb") as stream:
            raw = stream.read(2049)
    except FileNotFoundError as error:
        role = "Manager" if path == manager_path() else "Named agent host"
        raise AgentError("descriptor-absent",
                         f"{role} descriptor is absent. Start it explicitly; clients never launch it.") from error
    except OSError as error:
        raise AgentError("descriptor-unreadable",
                         "Descriptor could not be read; check access without printing its private contents.") from error
    if len(raw) > 2048:
        raise AgentError("descriptor-invalid", "Descriptor exceeds the supported size; it was retained.")
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise AgentError("descriptor-invalid", "Descriptor is not valid UTF-8 JSON; it was retained.") from error
    if (not isinstance(value, dict) or set(value) != {"version", "port", "token", "pid", "instance"}
            or value["version"] != 1 or type(value["port"]) is not int
            or not 1 <= value["port"] <= 65535 or type(value["pid"]) is not int
            or not 1 <= value["pid"] <= 0xFFFFFFFF or not isinstance(value["token"], str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{43}", value["token"])
            or not isinstance(value["instance"], str)
            or not re.fullmatch(r"[0-9a-f]{32}", value["instance"])):
        raise AgentError("descriptor-invalid", "Invalid descriptor fields; do not reuse an old host.")
    return value


def call(descriptor: dict, payload: dict, *, timeout=20) -> dict:
    connection = http.client.HTTPConnection("127.0.0.1", descriptor["port"], timeout=timeout)
    origin = f"http://127.0.0.1:{descriptor['port']}"
    connected = False
    try:
        connection.connect()
        connected = True
        connection.request("POST", "/api/agent", json.dumps(payload), {
            "Origin": origin, "X-Verona-Token": descriptor["token"],
            "Content-Type": "application/json",
        })
        response = connection.getresponse()
        raw = response.read(65537)
        if len(raw) > 65536:
            raise RuntimeError("Agent host returned an oversized response.")
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError) as error:
            raise AgentError("response-invalid",
                             "Endpoint returned invalid JSON; no action was automatically retried.") from error
        if not isinstance(result, dict):
            raise AgentError("response-invalid", "Endpoint returned a non-object response.")
        if response.status != 200:
            if response.status == 403:
                raise AgentError("authentication-rejected",
                                 "Endpoint rejected the capability or origin (HTTP 403). "
                                 "The descriptor may be stale; do not print it or retry speech.")
            raise RuntimeError(result.get("error", f"Agent host failed ({response.status})."))
        return result
    except ConnectionRefusedError as error:
        raise AgentError("connection-lost" if connected else "connection-refused",
                         ("Connection failed after connecting; an action may have started."
                          if connected else
                          "Connection to the descriptor's loopback endpoint was refused. "
                          "This does not prove its owner exited.")
                         + " No speech was automatically retried. Run VeronaAgent.cmd doctor.") from error
    except TimeoutError as error:
        code = "response-timeout" if connected else "connect-timeout"
        message = ("Endpoint connected but the request/response timed out; an action may have started."
                   if connected else
                   "Connection to the descriptor's loopback endpoint timed out; "
                   "this alone does not establish a stale descriptor.")
        raise AgentError(code, message + " No speech was automatically retried. "
                         "Run VeronaAgent.cmd doctor.") from error
    except OSError as error:
        raise AgentError("connection-lost" if connected else "connect-failed",
                         ("Connection was lost after connecting; an action may have started."
                          if connected else "Could not connect to the descriptor's loopback endpoint.")
                         + " No speech was automatically retried. Run VeronaAgent.cmd doctor.") from error
    except http.client.HTTPException as error:
        raise AgentError("response-invalid",
                         "Endpoint returned an incomplete or invalid HTTP response; "
                         "an action may have started. No speech was automatically retried.") from error
    finally:
        connection.close()


def descriptor_process_state(pid: int) -> str:
    """Check only the recorded PID, never treating a live PID as verified ownership."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return "exited" if ctypes.get_last_error() == 87 else "unknown"
        try:
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
                return "unknown"
            return "running-or-reused" if code.value == 259 else "exited"
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return "exited"
    except OSError:
        return "unknown"
    return "running-or-reused"


def diagnose_manager(*, timeout=2) -> dict:
    """Read-only status probe; excludes tokens, ports, instance IDs and speech."""
    try:
        descriptor = read_descriptor(manager_path())
    except AgentError as error:
        return {"ready": False, "code": error.code, "error": str(error),
                "recoverable": False}
    process = descriptor_process_state(descriptor["pid"])
    try:
        status = call(descriptor, {"action": "status"}, timeout=timeout)
    except AgentError as error:
        recoverable = process == "exited" and error.code in {
            "connection-refused", "connect-timeout", "connect-failed"}
        return {"ready": False, "code": error.code, "error": str(error),
                "descriptorProcess": process, "recoverable": recoverable,
                "nextStep": ("Recorded owner has exited. With recovery permission, run "
                             "VeronaAgent.cmd recover-manager, then explicitly start Verona.cmd."
                             if recoverable else
                             "Retain the descriptor; verify its owner before any restart or recovery.")}
    except RuntimeError:
        return {"ready": False, "code": "endpoint-rejected",
                "error": "Endpoint rejected the status probe; descriptor retained.",
                "descriptorProcess": process, "recoverable": False}
    ready = status.get("manager") is True and status.get("ready") is True
    return {"ready": ready, "code": "ready" if ready else "manager-unverified",
            "descriptorProcess": process, "recoverable": False}


def recover_manager() -> dict:
    """Explicit dead-owner recovery, serialized separately from descriptor creation."""
    path = manager_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Keep one byte-locked file: the OS releases its lock even if recovery crashes.
    with (path.parent / "manager-recovery.lock").open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"\0")
            lock.flush()
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        original = read_descriptor(path)
        diagnosis = diagnose_manager()
        if not diagnosis["recoverable"]:
            raise AgentError("recovery-refused",
                             "Manager recovery refused: owner is live/unknown, endpoint responded, "
                             "or descriptor is invalid. No descriptor was removed.")
        if (read_descriptor(path) != original
                or descriptor_process_state(original["pid"]) != "exited"):
            raise AgentError("recovery-refused",
                             "Manager ownership changed during recovery; descriptor retained.")
        path.unlink()
    return {"state": "recovered", "managerStarted": False,
            "message": "Removed only the exited owner's manager descriptor. "
                       "No head was closed and no speech was retried. Start Verona.cmd explicitly."}


def attributed_speech(speaker: str, raw: bytes) -> str:
    if (not isinstance(speaker, str) or not 1 <= len(speaker.strip()) <= 60
            or not speaker.isprintable() or not any(c.isalpha() for c in speaker)
            or re.search(r"[0-9a-f]{32}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}",
                         speaker, re.IGNORECASE)):
        raise ValueError("Supply --speaker as a readable 1-60 character chat name, not a UUID or control text.")
    if len(raw) > 8192:
        raise ValueError("Speech input exceeds 8192 UTF-8 bytes.")
    text = raw.decode("utf-8-sig").strip()
    if not text or len(text) > 280:
        raise ValueError("Pipe 1-280 characters of UTF-8 plain text to speech.")
    text = f"From {speaker.strip()}. {text}"
    if len(text) > 280:
        raise ValueError("Chat attribution and update must fit 280 characters; shorten the update.")
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    commands.add_parser("open-manager", help="Open only a responding existing manager; never starts or recovers it.")
    commands.add_parser("doctor", help="Read-only manager diagnosis; never starts or removes anything.")
    commands.add_parser("recover-manager", help="Explicitly remove only a verified dead-owner manager descriptor.")
    from .session_config import MODELS, COLOR_KEYS, colors_patch

    def speech_options(command):
        command.add_argument("--id", default=uuid.uuid4().hex, help="Retain this request ID before submitting.")
        command.add_argument("--speaker", required=True,
                             help="Sending chat's readable name, not its UUID or the head name.")
        command.add_argument("--voice")
        command.add_argument("--expression", default="neutral")
        command.add_argument("--intensity", type=float, default=.35)
        command.add_argument("--gain", type=int, choices=(2, 4), default=4)
        command.add_argument("--voice-only", action="store_true", help="Skip neural motion explicitly.")
        command.add_argument("--timeout", type=float,
                             help="Optional total wait budget in seconds (at least 1); default waits for completion.")

    for name in ("join", "shared-status", "shared-say", "shared-stop", "shared-profile",
                 "shared-recreate", "shared-watch", "shared-event-ack", "leave"):
        command = commands.add_parser(name)
        command.add_argument("--client", required=True, help="This chat's UUID without hyphens.")
        if name == "join":
            target = command.add_mutually_exclusive_group()
            target.add_argument("--head", help="Explicitly choose this existing named head.")
            target.add_argument("--new", action="store_true", help="Explicitly create a new properly named head.")
            command.add_argument("--no-open", action="store_true", help="Do not open the manager's choice UI.")
            command.add_argument("--model", choices=("random", *MODELS),
                                 help="New heads default to a random variant; explicit choices are preserved.")
            command.add_argument("--voice")
            command.add_argument("--performance-mode", action="store_true")
            command.add_argument("--mouth-transparency", action="store_true")
            for key in COLOR_KEYS:
                command.add_argument(f"--{key}-color")
        elif name == "shared-say":
            speech_options(command)
        elif name in ("shared-status", "shared-stop"):
            command.add_argument("--id", required=name == "shared-stop")
        elif name == "shared-profile":
            command.add_argument("--set", action="store_true", help="Replace your visual patch from JSON stdin.")
        elif name == "shared-watch":
            command.add_argument("--seconds", type=float, default=28800,
                                 help="Passive delivery for automatic join enrollment; 1-86400 seconds.")
            command.add_argument("--adopt-legacy", action="store_true",
                                 help="Explicit first-adoption listener for a planned operator recommission only.")
        elif name == "shared-event-ack":
            command.add_argument("--event", required=True, help="Acknowledge this exact lifecycle event before catch-up.")
        elif name == "shared-recreate":
            command.add_argument("--id", required=True, help="Retain this operation ID; inspect, never resubmit on loss.")
            command.add_argument("--confirm", action="store_true", required=True,
                                 help="Only after the user explicitly authorises recreation.")
            command.add_argument("--model", choices=tuple(MODELS))
            command.add_argument("--performance-mode", action=argparse.BooleanOptionalAction, default=None)
            command.add_argument("--mouth-transparency", action=argparse.BooleanOptionalAction, default=None)
    for name in ("host", "create", "status", "controls", "say", "stop", "configure", "settings", "close"):
        command = commands.add_parser(name)
        command.add_argument("--session", required=True, help="Explicit named host; no global default.")
        if name in ("host", "create", "configure"):
            for key in COLOR_KEYS:
                command.add_argument(f"--{key}-color", help="RGB hex, or 'default' to restore original.")
        if name in ("host", "create"):
            command.add_argument("--model", choices=("random", *MODELS), default="random",
                                 help="Random supported variant by default; select a model to override.")
            command.add_argument("--voice", help="Installed voice; manager otherwise reserves an unused voice.")
            command.add_argument("--performance-mode", action="store_true",
                                 help="Create a performance-only head: 10% idle / 100% speaking. Fixed for its lifetime.")
            command.add_argument("--mouth-transparency", action="store_true",
                                 help="Opt into transparent wide mouth openings. Off by default; fixed at creation.")
        if name == "say":
            speech_options(command)
        elif name == "settings":
            command.add_argument("--set", action="store_true", required=True,
                                 help="Apply one live setting from bounded JSON stdin; all clients see it.")
        elif name == "stop":
            command.add_argument("--id", required=True, help="Cancel only this request, not another speaker.")
    args = parser.parse_args()
    try:
        if (args.command not in ("list", "doctor", "status", "controls", "shared-status",
                                 "shared-profile", "shared-watch", "shared-event-ack",
                                 "stop", "shared-stop", "leave", "close")
                or (args.command == "shared-profile" and args.set)):
            from .maintenance import ensure_available
            ensure_available()
        if args.command in ("say", "shared-say"):
            if args.timeout is not None and (not math.isfinite(args.timeout) or args.timeout < 1):
                raise ValueError("An explicit speech wait budget must be finite and at least 1 second.")
            text = attributed_speech(args.speaker, sys.stdin.buffer.read(8193))
        if args.command == "open-manager":
            import webbrowser
            descriptor = read_descriptor(manager_path())
            status = call(descriptor, {"action": "status"}, timeout=2)
            if status.get("manager") is not True or status.get("ready") is not True:
                raise RuntimeError("Existing endpoint is not a ready Verona manager; nothing was restarted.")
            if not webbrowser.open(f"http://127.0.0.1:{descriptor['port']}/#{descriptor['token']}"):
                raise RuntimeError("Could not open the existing manager in the default browser.")
            print(json.dumps({"opened": True}), flush=True)
            return
        if args.command == "doctor":
            result = diagnose_manager()
            print(json.dumps(result), flush=True)
            if not result["ready"]:
                raise SystemExit(1)
            return
        if args.command == "recover-manager":
            print(json.dumps(recover_manager()), flush=True)
            return
        if args.command == "list":
            print(json.dumps(call(read_descriptor(manager_path()), {"action": "list"})), flush=True)
            return
        if args.command in ("shared-watch", "shared-event-ack"):
            from .head_events import acknowledge, watch
            identity = shared_client(args.client)
            result = (watch(read_descriptor(manager_path()), identity, args.seconds, adopt_legacy=args.adopt_legacy)
                      if args.command == "shared-watch" else acknowledge(identity, args.event))
            print(json.dumps(result, allow_nan=False), flush=True)
            return
        if args.command in ("join", "shared-status", "shared-say", "shared-stop",
                            "shared-profile", "shared-recreate", "leave"):
            manager = read_descriptor(manager_path())
            identity = shared_client(args.client, create=args.command == "join")
            payload = {"action": args.command, **identity}
            if args.command == "join":
                if args.head is not None:
                    payload["session"] = args.head
                if args.new:
                    payload["new"] = True
                options = {key: value for key in ("model", "voice")
                           if (value := getattr(args, key)) is not None}
                colors = colors_patch({key: None if value == "default" else value
                                       for key in COLOR_KEYS
                                       if (value := getattr(args, key + "_color")) is not None})
                if colors:
                    options["colors"] = colors
                if args.performance_mode:
                    options["performanceMode"] = True
                if args.mouth_transparency:
                    options["mouthTransparency"] = True
                payload["options"] = options
            elif args.command in ("shared-status", "shared-stop") and args.id:
                payload["id"] = args.id
            elif args.command == "shared-profile" and args.set:
                raw = sys.stdin.buffer.read(8193)
                if len(raw) > 8192:
                    raise ValueError("Profile JSON exceeds 8192 bytes.")
                payload["profile"] = json.loads(raw.decode("utf-8-sig"))
            elif args.command == "shared-recreate":
                options = {key: value for key, value in (
                    ("model", args.model), ("performanceMode", args.performance_mode),
                    ("mouthTransparency", args.mouth_transparency)) if value is not None}
                payload.update(id=args.id, confirmed=args.confirm, options=options)
            if args.command == "shared-say":
                payload.update(id=args.id, speech={
                    "text": text, "voice": args.voice, "expression": args.expression,
                    "intensity": args.intensity, "gain": args.gain,
                    "mode": "voice" if args.voice_only else "face"})
                started = time.monotonic()
                try:
                    result = call(manager, payload)
                    while result["state"] not in ("completed", "failed", "cancelled", "uncertain"):
                        pause = min(150, max(0, result.get("replacementPauseSeconds", 0)))
                        remaining = None if args.timeout is None else args.timeout + pause - (time.monotonic() - started)
                        if remaining is not None and remaining <= 0:
                            call(manager, {"action": "shared-stop", **identity, "id": args.id})
                            raise RuntimeError("Shared wait timed out; own cancellation requested, not completion.")
                        result = call(manager, {"action": "shared-status", **identity,
                                               "id": args.id, "seconds": 10 if remaining is None else min(10, remaining)})["request"]
                except KeyboardInterrupt:
                    call(manager, {"action": "shared-stop", **identity, "id": args.id})
                    raise RuntimeError("Interrupted; only this client's request was cancelled.") from None
                result["clientSeconds"] = time.monotonic() - started
            else:
                result = call(manager, payload)
                if args.command == "join" and result.get("state") == "choosing":
                    print("Choose a head in the Verona manager within two minutes; "
                          "otherwise a new, uniquely named head will be created.", file=sys.stderr, flush=True)
                    if not args.no_open:
                        import webbrowser
                        if not webbrowser.open(f"http://127.0.0.1:{manager['port']}/#{manager['token']}"):
                            raise RuntimeError("Could not open head selection; use the existing manager or cancel.")
                    try:
                        while result.get("state") == "choosing":
                            time.sleep(min(1, max(.05, result["secondsRemaining"])))
                            result = call(manager, payload)
                    except KeyboardInterrupt:
                        call(manager, {"action": "leave", **identity})
                        raise RuntimeError("Head selection cancelled; no timeout fallback remains.") from None
            print(json.dumps(result, allow_nan=False), flush=True)
            if result.get("state") in ("failed", "cancelled", "uncertain"):
                raise SystemExit(1)
            return
        path = session_path(args.session)
        if args.command == "create":
            colors = colors_patch({key: None if value == "default" else value
                                   for key in COLOR_KEYS
                                   if (value := getattr(args, key + "_color")) is not None})
            print(json.dumps(call(read_descriptor(manager_path()), {
                "action":"create","session":args.session,"model":args.model,"colors":colors,
                **({"voice": args.voice} if args.voice is not None else {}),
                **({"performanceMode": True} if args.performance_mode else {}),
                **({"mouthTransparency": True} if args.mouth_transparency else {})})), flush=True)
            return
        if args.command == "host":
            from .agent_host import host
            colors = colors_patch({key: None if value == "default" else value
                                   for key in COLOR_KEYS
                                   if (value := getattr(args, key + "_color")) is not None})
            host(path, model=args.model, colors=colors, voice=args.voice,
                 performance_mode=args.performance_mode, mouth_transparency=args.mouth_transparency)
            return
        descriptor = read_descriptor(path)
        def mutate(request):
            status = call(descriptor, {"action": "status"})
            if status.get("sharing") is True:
                return call(read_descriptor(manager_path()), {**request, "session": args.session})
            if request["action"] == "settings":
                request = {**request, "action": "configure"}
            return call(descriptor, request)
        if args.command in ("status", "controls"):
            result = call(descriptor, {"action": "status"})
            if args.command == "controls":
                from .session_config import PROFILE_CONTROLS
                result = {"session": args.session, "ready": result.get("ready"),
                          "creationOnly": ["model", "performanceMode", "mouthTransparency"],
                          "controls": [{**control, "profile": control["id"] in PROFILE_CONTROLS}
                                       for control in result.get("controls", [])]}
        elif args.command == "configure":
            colors = colors_patch({key: None if value == "default" else value
                                   for key in COLOR_KEYS
                                   if (value := getattr(args, key + "_color")) is not None})
            if not colors:
                raise ValueError("Supply at least one --FEATURE-color.")
            result = mutate({"action": "configure", "colors": colors})
        elif args.command == "settings":
            raw = sys.stdin.buffer.read(8193)
            if len(raw) > 8192:
                raise ValueError("Settings JSON exceeds 8192 bytes.")
            result = mutate({"action": "settings", "settings": json.loads(raw.decode("utf-8-sig"))})
        elif args.command == "close":
            result = mutate({"action": "close"})
        elif args.command == "stop":
            result = call(descriptor, {"action": "cancel", "id": args.id})
        else:
            started = time.monotonic()
            try:
                result = call(descriptor, {
                    "action": "say", "id": args.id, "text": text, "voice": args.voice,
                    "expression": args.expression, "intensity": args.intensity, "gain": args.gain,
                    "mode": "voice" if args.voice_only else "face",
                })
                while result["state"] not in ("completed", "failed", "cancelled"):
                    remaining = None if args.timeout is None else args.timeout - (time.monotonic() - started)
                    if remaining is not None and remaining <= 0:
                        call(descriptor, {"action": "cancel", "id": args.id})
                        raise RuntimeError("Speech wait timed out; cancellation requested, not completion.")
                    result = call(descriptor, {"action": "wait", "id": args.id,
                                               "version": result["version"],
                                               "seconds": 10 if remaining is None else min(10, remaining)})
            except KeyboardInterrupt:
                call(descriptor, {"action": "cancel", "id": args.id})
                raise RuntimeError("Interrupted; cancellation requested for this speech only.") from None
            result["clientSeconds"] = time.monotonic() - started
        print(json.dumps(result, allow_nan=False), flush=True)
        if result.get("state") in ("failed", "cancelled"):
            raise SystemExit(1)
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        print(json.dumps({"error": str(error),
                          **({"code": error.code} if isinstance(error, AgentError) else {}),
                          **({"id": args.id} if args.command in ("say", "stop", "shared-say", "shared-stop") else {})}),
              file=sys.stderr, flush=True)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
