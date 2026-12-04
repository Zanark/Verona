"""Join-owned head broadcasts; host waiters deliver metadata, never recover or replay."""

import ctypes
import errno
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import threading
import time
import uuid

from .agent import AgentError, call, manager_path, private_descriptor, read_descriptor, session_path
from .session_config import cosmetic_profile
from .spotify_duck import lock, unlock


def directory():
    return manager_path().parent / "subscriptions"


def client_path(client, suffix):
    if not isinstance(client, str) or not re.fullmatch(r"[0-9a-f]{32}", client):
        raise ValueError("Invalid lifecycle client identity.")
    return directory() / f"{client}.{suffix}"


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(uuid.uuid4().hex + ".tmp")
    try:
        private_descriptor(temporary, value)
        deadline = time.monotonic() + 1
        while True:
            try:
                os.replace(temporary, path)
                break
            except PermissionError as error:
                if (os.name != "nt" or (getattr(error, "winerror", None) not in {5, 32, 33}
                                       and error.errno != errno.EACCES)
                        or time.monotonic() >= deadline):
                    raise
                time.sleep(.025)
    finally:
        if temporary.exists():
            temporary.unlink()


def read(path, maximum=16384):
    deadline = time.monotonic() + 1
    while True:
        try:
            with path.open("rb") as stream:
                raw = stream.read(maximum + 1)
            break
        except PermissionError as error:
            # Windows can briefly deny opens during atomic rename/scanner activity.
            if (os.name != "nt" or (getattr(error, "winerror", None) not in {5, 32, 33}
                                   and error.errno != errno.EACCES)
                    or time.monotonic() >= deadline):
                raise
            time.sleep(.025)
    if len(raw) > maximum:
        raise ValueError("Lifecycle record exceeds its bound; inspect without replay.")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Invalid lifecycle record; inspect without replay.")
    return value


def signed(value, token):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return {"value": value, "signature": hmac.new(token.encode(), raw, hashlib.sha256).hexdigest()}


def verified(value, token):
    if (set(value) != {"value", "signature"} or not isinstance(value["value"], dict)
            or not isinstance(value["signature"], str)
            or not hmac.compare_digest(signed(value["value"], token)["signature"], value["signature"])):
        raise ValueError("Lifecycle signature changed; no rejoin or speech was attempted.")
    return value["value"]


class DirectoryChanges:
    def __init__(self):
        if os.name != "nt":
            raise RuntimeError("Lifecycle notifications currently require the Windows native host.")
        from ctypes import wintypes
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
        self.kernel.FindFirstChangeNotificationW.restype = wintypes.HANDLE
        self.kernel.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
        self.kernel.FindNextChangeNotification.restype = wintypes.BOOL
        self.kernel.FindCloseChangeNotification.argtypes = [wintypes.HANDLE]
        self.kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.kernel.WaitForSingleObject.restype = wintypes.DWORD
        self.handle = self.kernel.FindFirstChangeNotificationW(str(directory()), False, 0x11)
        if self.handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())

    def wait(self, seconds):
        result = self.kernel.WaitForSingleObject(self.handle, max(1, int(seconds * 1000)))
        if result == 258:
            return False
        if result != 0:
            raise ctypes.WinError(ctypes.get_last_error())
        if not self.kernel.FindNextChangeNotification(self.handle):
            raise ctypes.WinError(ctypes.get_last_error())
        return True

    def close(self):
        if not self.kernel.FindCloseChangeNotification(self.handle):
            raise ctypes.WinError(ctypes.get_last_error())


class HeadEvents:
    def __init__(self, descriptor):
        self.descriptor = descriptor
        self.lock = threading.RLock()

    def records(self, name):
        paths = list(directory().glob("*.subscription.json"))
        if len(paths) > 256:
            raise RuntimeError("Lifecycle membership inventory exceeds its bound.")
        values = []
        for path in paths:
            wrapped = read(path)
            candidate = wrapped.get("value", {})
            if candidate.get("manager") == self.descriptor["instance"] and candidate.get("session") == name:
                values.append(verified(wrapped, self.descriptor["token"]))
        return values

    def attach(self, identity, name, profile, *, saved=None, version=None):
        from .shared import SharedHead
        SharedHead.validate_client(identity["client"], identity["clientToken"])
        client = identity["client"]
        with self.lock:
            path = client_path(client, "subscription.json")
            try:
                previous = read(path)
            except FileNotFoundError:
                previous = None
            same = (previous is not None
                    and previous.get("value", {}).get("manager") == self.descriptor["instance"]
                    and previous.get("value", {}).get("session") == name)
            previous = saved if saved is not None else (
                verified(previous, self.descriptor["token"]) if same else None)
            if len(list(directory().glob("*.subscription.json"))) >= 256 and not path.exists():
                raise RuntimeError("Lifecycle membership reached its bound; inspect stale registrations.")
            try:
                head = read_descriptor(session_path(name))["instance"]
            except AgentError as error:
                if error.code != "descriptor-absent":
                    raise
                head = None
            history = feed(name)["events"]
            value = {"client": client, "clientToken": identity["clientToken"], "session": name,
                     "manager": self.descriptor["instance"], "head": head,
                     "membership": previous["membership"] if previous else uuid.uuid4().hex,
                     "profile": cosmetic_profile(profile),
                     "profileVersion": version if version is not None else (
                         previous.get("profileVersion", 0) if previous else 0),
                     "cursor": previous.get("cursor") if previous else (
                         history[-1]["current"]["value"]["eventId"] if history else None),
                     "pending": previous.get("pending") if previous else None,
                     "created": previous["created"] if previous else time.time()}
            write(path, signed(value, self.descriptor["token"]))
            return {"subscribed": True, "membership": value["membership"]}

    def profile(self, client, value, version):
        with self.lock:
            path = client_path(client, "subscription.json")
            record = verified(read(path), self.descriptor["token"])
            write(path, signed({**record, "profile": cosmetic_profile(value), "profileVersion": version},
                               self.descriptor["token"]))

    def acknowledge(self, client, event_id):
        with self.lock:
            path = client_path(client, "subscription.json")
            record = verified(read(path), self.descriptor["token"])
            if record["pending"] != event_id and record["cursor"] != event_id:
                raise ValueError("No matching lifecycle event for this joined client.")
            record.update(cursor=event_id, pending=None)
            write(path, signed(record, self.descriptor["token"]))
            return {"acknowledged": True, "eventId": event_id}

    def prepare_event(self, name, before, kind, operation, *, previous=None, after=None, client=None):
        if kind not in {"recommissioned", "refresh-failed", "closed", "left", "maintenance"}:
            raise ValueError("Unknown lifecycle event.")
        previous = previous or self.descriptor
        records = [r for r in self.records(name) if client is None or r["client"] == client]
        event = {"eventId": hashlib.sha256(
                f"{operation}:{name}:{kind}:{client or 'all'}".encode()).hexdigest()[:32],
                "kind": kind, "operation": operation, "session": name,
                 "managerBefore": previous["instance"], "headBefore": before,
                 "managerAfter": self.descriptor["instance"], "headAfter": after,
                 "memberships": [r["membership"] for r in records], "created": time.time()}
        history = feed(name)
        history["events"] = [*history["events"], {
            "previous": signed(event, previous["token"]),
            "current": signed(event, self.descriptor["token"])}][-64:]
        for record in records:
            if record["cursor"] != event["eventId"]:
                record["pending"] = event["eventId"]
            if kind == "recommissioned":
                record["head"] = after
            write(client_path(record["client"], "subscription.json"), signed(record, self.descriptor["token"]))
        def commit():
            write(feed_path(name), history)
            if kind in {"closed", "left"}:
                for record in records:
                    client_path(record["client"], "subscription.json").unlink()
            return len(records)
        return commit

    def publish(self, name, before, kind, operation, *, after=None, client=None):
        with self.lock:
            return self.prepare_event(name, before, kind, operation, after=after, client=client)()


def feed_path(name):
    session_path(name)
    return directory() / f"head-{name}.events.json"


def feed(name):
    try:
        value = read(feed_path(name), maximum=262144)
    except FileNotFoundError:
        return {"version": 1, "events": []}
    if (set(value) != {"version", "events"} or value["version"] != 1
            or not isinstance(value["events"], list) or len(value["events"]) > 64):
        raise ValueError("Invalid bounded head lifecycle feed.")
    return value


def consume(manager, identity, registration, wrapped):
    try:
        current = read_descriptor(manager_path())
    except AgentError as error:
        if error.code != "descriptor-absent":
            raise
        current = manager
    event = verified(wrapped["current"], current["token"])
    if (registration["membership"] not in event.get("memberships", [])
            or event.get("session") != registration["session"]
            or event["eventId"] == registration.get("cursor")):
        return None
    if current["instance"] != manager["instance"]:
        verified(wrapped["previous"], manager["token"])
        if (event["managerBefore"] != manager["instance"]
                or event["headBefore"] != registration["head"]):
            raise RuntimeError("Lifecycle predecessor changed; inspect without client recovery.")
    age = time.time() - event["created"]
    if not 0 <= age <= 600:
        raise RuntimeError("Lifecycle event is stale; inspect before rejoining or summarising.")
    if event["kind"] == "maintenance":
        return None
    if event["kind"] not in {"recommissioned", "refresh-failed", "closed", "left"}:
        raise ValueError("Unknown signed lifecycle event; no rejoin attempted.")
    receipt = {key: event[key] for key in ("eventId", "kind", "operation", "session")}
    receipt.update(state="claimed", summaryRequired=False, membershipRecoveredByVerona=False)
    write(client_path(identity["client"], "receipt.json"), receipt)
    if event["kind"] == "recommissioned":
        head = read_descriptor(session_path(event["session"]))
        if current["instance"] != event["managerAfter"] or head["instance"] != event["headAfter"]:
            raise RuntimeError("Recommissioned owner changed again; no fallback head or speech was created.")
        record = verified(read(client_path(identity["client"], "subscription.json")), current["token"])
        if (record["membership"] != registration["membership"] or record["pending"] != event["eventId"]
                or record["manager"] != current["instance"] or record["head"] != head["instance"]):
            raise RuntimeError("Verona has not confirmed this client's preserved membership; no client-side recovery attempted.")
        receipt["membershipRecoveredByVerona"] = event["managerBefore"] != event["managerAfter"]
        receipt["summaryRequired"] = True
    receipt["state"] = "emission-intended"
    write(client_path(identity["client"], "receipt.json"), receipt)
    return receipt


def watch(manager, identity, seconds, *, adopt_legacy=False):
    if not 1 <= seconds <= 86400:
        raise ValueError("Lifecycle subscription must be bounded to 1-86400 seconds.")
    client = identity["client"]
    path = client_path(client, "lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        try:
            private_descriptor(path, {})
        except FileExistsError:
            pass
    with path.open("r+b") as handle:
        try:
            lock(handle)
        except OSError as error:
            if error.errno in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                raise RuntimeError("This chat already has an active lifecycle subscription.") from error
            raise
        changes = None
        try:
            changes = DirectoryChanges()
            status = call(manager, {"action": "shared-status", **identity})
            if adopt_legacy:
                head = call(manager, {"action": "inspect", "session": status["session"]})
                if not head.get("ready") or head.get("voiceOwnership") != 1:
                    raise RuntimeError("Legacy subscription adoption requires this client's confirmed compatible head.")
                profile = call(manager, {"action": "shared-profile", **identity})
                HeadEvents(manager).attach(identity, status["session"], profile["profile"],
                                           version=profile["profileVersion"])
            else:
                if status.get("lifecycle", {}).get("subscribed") is not True:
                    raise RuntimeError("Running Manager predates automatic join enrollment; coordinate its upgrade.")
            registration = verified(read(client_path(client, "subscription.json")), manager["token"])
            print(json.dumps({"subscribed": True, "listening": True, "session": registration["session"],
                              "automaticEnrollment": not adopt_legacy}), flush=True)
            deadline = time.monotonic() + seconds
            while True:
                history = feed(registration["session"])["events"]
                cursor = next((index for index, item in enumerate(history)
                               if item["current"]["value"]["eventId"] == registration.get("cursor")), None)
                if cursor is not None:
                    history = history[cursor + 1:]
                for wrapped in reversed(history):
                    candidate = wrapped["current"]["value"]
                    if (candidate["created"] >= registration["created"]
                            and candidate["eventId"] != registration.get("cursor")
                            and registration["membership"] in candidate["memberships"]):
                        result = consume(manager, identity, registration, wrapped)
                        if result is not None:
                            return result
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not changes.wait(remaining):
                    return {"kind": "subscription-expired", "summaryRequired": False}
        finally:
            if changes is not None:
                changes.close()
            unlock(handle)


def acknowledge(identity, event_id):
    path = client_path(identity["client"], "receipt.json")
    value = read(path)
    if value.get("eventId") != event_id or value.get("state") not in {"emission-intended", "acknowledged"}:
        raise ValueError("No matching emitted lifecycle event; inspect without replay.")
    if value["state"] != "acknowledged" and value["kind"] == "recommissioned":
        result = call(read_descriptor(manager_path()), {"action": "shared-event-ack", **identity, "event": event_id})
        if result.get("acknowledged") is not True:
            raise RuntimeError("Lifecycle awareness was not confirmed; no catch-up submitted.")
    value["state"] = "acknowledged"
    write(path, value)
    return value
