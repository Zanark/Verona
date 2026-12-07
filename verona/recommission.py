"""Explicit, checkpointed Manager/head refresh. Never resume uncertain mutations."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from .agent import (AgentError, call, descriptor_process_state, manager_path,
                    read_descriptor, session_path)
from .head_events import HeadEvents, read, write
from .maintenance import begin, end, ensure_head_allowed
from .shared import apply_profile


def operation_path(identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{32}", identifier):
        raise ValueError("Retain a fresh 32-character operation ID before recommission.")
    return manager_path().parent / "recommission" / f"{identifier}.json"


def checkpoint(identifier):
    return read(operation_path(identifier), maximum=4194304)


def exited_external(head):
    if head.get("owned") is not False or head.get("exited") is not True:
        return None
    descriptor = read_descriptor(session_path(head["session"]))
    try:
        call(descriptor, {"action": "status"}, timeout=.8)
    except AgentError as error:
        if (error.code not in {"connection-refused", "connect-timeout", "connect-failed"}
                or descriptor_process_state(descriptor["pid"]) != "exited"
                or read_descriptor(session_path(head["session"])) != descriptor):
            raise RuntimeError("External head exit/identity is unconfirmed; no exclusion was prepared.") from error
    else:
        raise RuntimeError("External head responded; no exclusion was prepared.")
    return {"session": head["session"], "descriptor": descriptor}


def prepare(manager, inventory, identifier):
    path = operation_path(identifier)
    if path.exists():
        raise RuntimeError("Recommission ID already exists; inspect it, never replay the operation.")
    begin(identifier)
    try:
        heads = inventory()
        if len(heads) > 64:
            raise RuntimeError("More than 64 inventory records; no bounded recommission was prepared.")
        saved, excluded = [], []
        for head in heads:
            external = exited_external(head)
            if external is not None:
                excluded.append(external)
                continue
            sharing = head.get("sharing")
            if (not head.get("owned") or not head.get("ready") or head.get("appearancePending")
                    or head.get("state") not in {"idle", "completed", "cancelled", "failed"}
                    or (isinstance(sharing, dict) and (sharing["active"] or sharing["queued"]))):
                raise RuntimeError("Recommission requires confirmed owned, idle heads and a drained FIFO.")
            if len(saved) >= 8:
                raise RuntimeError("More than eight owned heads; no bounded recommission was prepared.")
            descriptor = read_descriptor(session_path(head["session"]))
            members = HeadEvents(manager).records(head["session"])
            saved.append({"session": head["session"], "descriptor": descriptor,
                          "members": members,
                          "appearance": head["appearance"], "voice": head["voice"],
                          "profile": {"colors": head["appearance"]["colors"], "settings": {
                              c["id"]: c["value"] for c in head["controls"]
                              if not c.get("disabled") and c["id"] not in
                              {"voice", "performance-mode", "mouth-transparency"}}},
                          "clients": sharing.get("clients", 0) if isinstance(sharing, dict) else 0})
        value = {"id": identifier, "state": "prepared", "manager": manager,
                 "excludedExitedExternal": excluded,
                 "heads": saved, "cancelled": [], "created": time.time()}
        from .agent import private_descriptor
        path.parent.mkdir(parents=True, exist_ok=True)
        private_descriptor(path, value)
        return {"id": identifier, "state": "prepared", "heads": [h["session"] for h in saved],
                "excludedExitedExternal": [h["session"] for h in excluded]}
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        end(identifier)
        raise


def cancel_head(identifier, name):
    path = operation_path(identifier)
    value = checkpoint(identifier)
    if name not in value["cancelled"]:
        value["cancelled"].append(name)
        write(path, value)


def absent(path):
    try:
        read_descriptor(path)
    except AgentError as error:
        if error.code == "descriptor-absent":
            return True
        raise
    return False


def validate_bootstrap(identifier):
    value = checkpoint(identifier)
    if value["state"] != "starting" or value["id"] != identifier:
        raise RuntimeError("Recommission bootstrap is not in its confirmed startup phase.")
    for head in value.get("excludedExitedExternal", []):
        if (read_descriptor(session_path(head["session"])) != head["descriptor"]
                or descriptor_process_state(head["descriptor"]["pid"]) != "exited"):
            raise RuntimeError("Excluded external head changed; no successor was started.")
    for path, descriptor in [(manager_path(), value["manager"])] + [
            (session_path(h["session"]), h["descriptor"]) for h in value["heads"]]:
        if descriptor_process_state(descriptor["pid"]) != "exited" or not absent(path):
            raise RuntimeError("Original owner exit/removal is not proven; no successor was started.")


def wait_ready(descriptor_path, *, timeout=120, manager=False):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            descriptor = read_descriptor(descriptor_path)
            status = call(descriptor, {"action": "status"}, timeout=.8)
        except AgentError as error:
            if error.code not in {"descriptor-absent", "connection-refused", "connect-timeout", "connect-failed"}:
                raise
        else:
            if status.get("ready") and (not manager or status.get("manager") is True):
                return descriptor
        time.sleep(.1)
    raise TimeoutError("Successor readiness was not confirmed; inspect without launching another.")


def qualify(manager, head, identifier):
    from .audio_settings import read_settings
    from .windows_audio import SpotifyAudio
    audio = SpotifyAudio()
    def levels():
        with audio.sessions() as sessions:
            return {s.key: s.get_volume() for s in sessions if s.active}
    def request(value):
        return call(manager, {**value, "maintenanceOperation": identifier}, timeout=20)
    name = head["session"]
    try:
        before = levels()
        observed = dict(before)
        target = read_settings()["spotifyDuckingPercent"] / 100
        result = request({"action": "say", "session": name,
                          "text": "Verona development: the refreshed local voice is ready.",
                          "voice": None, "expression": "neutral", "intensity": .35,
                          "gain": 4, "mode": "face"})
        job = result["id"]
        record = checkpoint(identifier)
        record.setdefault("qualificationJobs", {})[name] = job
        write(operation_path(identifier), record)
        deadline = time.monotonic() + 180
        while result.get("state") not in {"completed", "failed", "cancelled", "uncertain"}:
            if time.monotonic() >= deadline:
                raise TimeoutError("Fresh voice qualification timed out; inspect its ID without replay.")
            time.sleep(.2)
            for key, level in levels().items():
                observed[key] = min(observed.get(key, level), level)
            result = request({"action": "inspect", "session": name})
            if result.get("id") != job:
                raise RuntimeError("Qualification job changed; no speech was replayed.")
        if result["state"] != "completed":
            raise RuntimeError("Fresh head speech failed: " + result.get("error", result["state"]))
        after = levels()
        if any(abs(observed.get(key, -1) - min(original, target)) > .00001
               or abs(after.get(key, -1) - original) > .00001 for key, original in before.items()):
            raise RuntimeError("Spotify duck/restore qualification changed or was not observed; inspect, never replay.")
        return {"session": name, "job": job, "state": "completed", "voice": head["voice"],
                "spotifyBefore": list(before.values()), "spotifyDuring": [observed[k] for k in before],
                "spotifyAfter": [after[k] for k in before], "spotifyTargetPercent": round(target * 100)}
    finally:
        audio.close()


def run(identifier, *, stay_with_manager=False):
    old = read_descriptor(manager_path())
    status = call(old, {"action": "status"})
    if operation_path(identifier).exists():
        raise RuntimeError("Recommission already has a checkpoint; inspect it, never rerun.")
    if status.get("lifecycleEvents") == 1:
        call(old, {"action": "prepare-recommission", "id": identifier}, timeout=20)
    else:
        # First adoption cannot export an older Manager's unregistered RAM clients.
        prepare(old, lambda: [
            call(old, {"action": "inspect", "session": h["session"]})
            for h in call(old, {"action": "list"})["sessions"]], identifier)
    path = operation_path(identifier)
    value = checkpoint(identifier)
    value["legacyAdoption"] = status.get("joinSubscriptions") != 1
    for head in value["heads"]:
        head["members"] = HeadEvents(old).records(head["session"])
        if not value["legacyAdoption"] and len(head["members"]) != head["clients"]:
            raise RuntimeError("Automatic membership inventory is incomplete; no head was closed.")
    value["state"] = "closing"
    write(path, value)
    for head in value["heads"]:
        latest = checkpoint(identifier)
        if head["session"] in latest["cancelled"]:
            continue
        if read_descriptor(session_path(head["session"])) != head["descriptor"]:
            raise RuntimeError("Head owner changed before closure; no replacement was guessed.")
        current = call(old, {"action": "inspect", "session": head["session"]})
        sharing = current.get("sharing")
        if (not current.get("ready") or current.get("appearancePending")
                or current.get("state") not in {"idle", "completed", "cancelled", "failed"}
                or (isinstance(sharing, dict) and (sharing["active"] or sharing["queued"]))):
            raise RuntimeError("Head changed or FIFO is busy at closure; no work was interrupted.")
        result = call(old, {"action": "close", "session": head["session"],
                           **({"maintenanceOperation": identifier} if status.get("lifecycleEvents") == 1 else {})})
        if result.get("state") != "closing":
            raise RuntimeError("Head close unconfirmed; inspect without replay.")
    if call(old, {"action": "shutdown", **(
            {"maintenanceOperation": identifier} if status.get("joinSubscriptions") == 1 else {})}).get("state") != "closing":
        raise RuntimeError("Manager shutdown unconfirmed; inspect without replay.")
    deadline = time.monotonic() + 60
    owners = [(manager_path(), old)] + [(session_path(h["session"]), h["descriptor"]) for h in value["heads"]]
    while not all(descriptor_process_state(d["pid"]) == "exited" and absent(p) for p, d in owners):
        if time.monotonic() >= deadline:
            raise TimeoutError("Original owners did not exit/remove descriptors; no process was killed or adopted.")
        time.sleep(.1)
    value = checkpoint(identifier)
    for head in value["heads"]:
        remaining = {r["client"] for r in HeadEvents(old).records(head["session"])}
        head["members"] = [r for r in head["members"] if r["client"] in remaining]
    value["state"] = "starting"
    write(path, value)
    environment = {**os.environ, "VERONA_RECOMMISSION_ID": identifier}
    from .resources import process_identity
    environment["VERONA_COORDINATOR_IDENTITY"] = json.dumps(process_identity(os.getpid()))
    child = subprocess.Popen([sys.executable, "-m", "verona.manager", "--no-open"],
                             cwd=Path(__file__).resolve().parents[1], env=environment,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    new = wait_ready(manager_path(), manager=True)
    proofs = []
    for head in value["heads"]:
        name, config = head["session"], head["appearance"]
        if name in checkpoint(identifier)["cancelled"]:
            continue
        ensure_head_allowed(name)
        result = call(new, {"action": "create", "session": name, "model": config["model"],
                           "colors": config["colors"], "voice": head["voice"],
                           "performanceMode": config["performanceMode"],
                           "mouthTransparency": config["mouthTransparency"],
                           "maintenanceOperation": identifier}, timeout=20)
        if result.get("state") != "starting":
            raise RuntimeError("Head creation unconfirmed; inspect without replay.")
        after = wait_ready(session_path(name))
        def dispatch(request):
            action = "settings" if "settings" in request else (
                "inspect" if request["action"] == "status" else request["action"])
            return call(new, {**request, "action": action, "session": name,
                              "maintenanceOperation": identifier}, timeout=20)
        apply_profile(dispatch, head["profile"], restore=True)
        proof = qualify(new, head, identifier)
        proof["instance"] = after["instance"]
        for member in head["members"]:
            restored = call(new, {"action": "restore-membership", "session": name, "member": member,
                                  "maintenanceOperation": identifier}, timeout=20)
            if restored.get("restored") is not True:
                raise RuntimeError("Service-owned membership restoration unconfirmed; inspect without replay.")
        proof["restoredClients"] = len(head["members"])
        proofs.append(proof)
    value = checkpoint(identifier)
    value.update(state="qualified", successor=new, proofs=proofs)
    write(path, value)
    notifications = []
    for proof in proofs:
        head = next(h for h in value["heads"] if h["session"] == proof["session"])
        notifications.append(HeadEvents(new).prepare_event(
            head["session"], head["descriptor"]["instance"], "recommissioned", identifier,
            previous=old, after=proof["instance"]))
    end(identifier)
    published = sum(commit() for commit in notifications)
    value.update(state="completed", publishedSubscriptions=published)
    write(path, value)
    result = {"id": identifier, "state": "completed", "heads": proofs,
              "excludedExitedExternal": [h["session"] for h in value.get("excludedExitedExternal", [])],
              "publishedSubscriptions": published, "legacyAdoption": value["legacyAdoption"],
              "priorClients": sum(h["clients"] for h in value["heads"])}
    if stay_with_manager:
        print(json.dumps(result), flush=True)
        code = child.wait()
        if code:
            raise RuntimeError(f"Recommissioned Manager exited with code {code}; no restart attempted.")
        return None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True)
    parser.add_argument("--confirm", action="store_true", required=True)
    parser.add_argument("--stay-with-manager", action="store_true",
                        help="Own the long-lived Manager process in the host's approved detached service lane.")
    args = parser.parse_args()
    result = run(args.id, stay_with_manager=args.stay_with_manager)
    if result is not None:
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
