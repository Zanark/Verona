"""Cooperating speech-only Spotify volume leases, with a pipe-lifetime guardian."""

from contextlib import contextmanager
import errno
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import uuid

from .audio_settings import DEFAULT_PERCENT, read_settings

DUCK_VOLUME = DEFAULT_PERCENT / 100
EPSILON = .00001
MAXIMUM_SECONDS = 35


def volume(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Invalid saved Spotify volume; inspect the ducking state.")
    return value


class DuckingState:
    def __init__(self, path):
        self.path = Path(path)

    def read(self):
        if not self.path.exists():
            return {}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if (not isinstance(data, dict) or set(data) != {"version", "sessions"}
                or type(data["version"]) is not int or data["version"] not in (1, 2)
                or not isinstance(data["sessions"], dict) or len(data["sessions"]) > 128):
            raise ValueError("Invalid Spotify restoration journal; no audio was changed.")
        for key, row in data["sessions"].items():
            if (not isinstance(key, str) or not 1 <= len(key) <= 8192
                    or not isinstance(row, dict)
                    or set(row) != ({"original", "applied", "overridden"}
                                    | ({"levels"} if data["version"] == 2 else set()))
                    or type(row["applied"]) is not bool or type(row["overridden"]) is not bool):
                raise ValueError("Invalid Spotify restoration entry; no audio was changed.")
            volume(row["original"])
            if data["version"] == 1:
                row["levels"] = [.05 if row["applied"] else row["original"]]
            if (not isinstance(row["levels"], list) or not 1 <= len(row["levels"]) <= 2):
                raise ValueError("Invalid Spotify restoration levels; inspect the journal.")
            for level in row["levels"]:
                volume(level)
        return data["sessions"]

    def save(self, rows):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        name = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             prefix="spotify-", suffix=".tmp", delete=False) as handle:
                name = Path(handle.name)
                json.dump({"version": 2, "sessions": rows}, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(name, self.path)
        finally:
            if name is not None and name.exists():
                name.unlink()

    def update(self, sessions, speaking, target=DUCK_VOLUME):
        target = volume(target)
        rows = self.read()
        current = {}
        for session in sessions:
            if session.key in current:
                raise RuntimeError("Duplicate Spotify session identity; no guessed volume change.")
            current[session.key] = session
        if len(current) > 128:
            raise RuntimeError("Too many Spotify sessions to manage safely.")
        changed = restored = 0
        if speaking:
            for key, session in current.items():
                actual = volume(session.get_volume())
                if key in rows:
                    row = rows[key]
                    if not row["overridden"] and not any(abs(actual - level) <= EPSILON for level in row["levels"]):
                        row["overridden"] = True
                        print("Spotify volume changed externally; preserving that choice.",
                              file=sys.stderr, flush=True)
                        self.save(rows)
                elif session.active:
                    row = {"original": actual, "applied": False, "overridden": False,
                           "levels": [actual]}
                    rows[key] = row
                    if len(rows) > 128:
                        raise RuntimeError("Spotify restoration journal reached its bounded capacity.")
                    self.save(rows)
                else:
                    continue
                if row["overridden"] or not session.active:
                    continue
                desired = min(row["original"], target)
                if abs(actual - desired) > EPSILON:
                    # Preserve both possible outcomes if the native write or process fails.
                    row["levels"] = [actual, desired]
                    row["applied"] = True
                    self.save(rows)
                    session.set_volume(desired)
                    row["levels"] = [desired]
                    row["applied"] = abs(desired - row["original"]) > EPSILON
                    self.save(rows)
                    changed += 1
        else:
            for key, row in list(rows.items()):
                session = current.get(key)
                if session is None and row["applied"] and not row["overridden"]:
                    continue
                if session is not None and row["applied"] and not row["overridden"]:
                    actual = volume(session.get_volume())
                    if any(abs(actual - level) <= EPSILON for level in row["levels"]):
                        if abs(actual - row["original"]) > EPSILON:
                            session.set_volume(row["original"])
                            restored += 1
                    else:
                        print("Spotify volume changed externally; previous volume was not forced.",
                              file=sys.stderr, flush=True)
                del rows[key]
                self.save(rows)
        return {"changed": changed, "restored": restored, "pending": len(rows) if not speaking else 0}


def lock(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def unlock(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_UN)


@contextmanager
def locked(path, *, timeout=3):
    with path.open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        deadline = time.monotonic() + timeout
        while True:
            try:
                lock(handle)
                break
            except OSError as error:
                if error.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                    raise
                if time.monotonic() >= deadline:
                    raise TimeoutError("Spotify ducking is busy; no audio change was replayed.") from error
                time.sleep(.025)
        try:
            yield
        finally:
            unlock(handle)


def occupied(directory, *, cleanup=True):
    paths = list(directory.glob("*.lease"))
    if len(paths) > 64:
        raise RuntimeError("Too many Spotify speech leases to inspect safely.")
    live = False
    for path in paths:
        try:
            held = False
            with path.open("r+b") as handle:
                try:
                    lock(handle)
                except OSError as error:
                    if error.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                        raise
                    held = True
                    live = True
                else:
                    unlock(handle)
            if not held and cleanup:
                path.unlink()
        except FileNotFoundError:
            continue
    return live


def run_guardian(directory, backend, source=sys.stdin, output=sys.stdout):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    journal = DuckingState(directory / "restore.json")
    lease = directory / (uuid.uuid4().hex + ".lease")
    stopped = threading.Event()
    errors = []

    def watch():
        try:
            line = source.readline(64)
            if line not in {"", "stop\n"}:
                errors.append("Invalid Spotify guardian control message.")
        except (OSError, ValueError) as error:
            errors.append(f"Spotify guardian control pipe failed: {error}")
        finally:
            stopped.set()

    thread = threading.Thread(target=watch, daemon=True)
    handle = None
    try:
        with locked(directory / "state.lock"):
            handle = lease.open("x+b")
            try:
                handle.write(b"\0")
                handle.flush()
                lock(handle)
            except OSError:
                handle.close()
                handle = None
                raise
            with backend.sessions() as sessions:
                journal.update(sessions, True, read_settings(directory / "settings.json")["spotifyDuckingPercent"] / 100)
        print(json.dumps({"ready": True}), file=output, flush=True)
        thread.start()
        deadline = time.monotonic() + MAXIMUM_SECONDS
        while not stopped.wait(.25):
            if time.monotonic() >= deadline:
                raise TimeoutError("Spotify speech lease timed out; its audio must stop before retrying.")
            with locked(directory / "state.lock"):
                occupied(directory)
                with backend.sessions() as sessions:
                    journal.update(sessions, True, read_settings(directory / "settings.json")["spotifyDuckingPercent"] / 100)
    finally:
        if handle is not None:
            try:
                with locked(directory / "state.lock"):
                    unlock(handle)
                    handle.close()
                    speaking = occupied(directory)
                    with backend.sessions() as sessions:
                        target = (read_settings(directory / "settings.json")["spotifyDuckingPercent"] / 100
                                  if speaking else DUCK_VOLUME)
                        result = journal.update(sessions, speaking, target)
            finally:
                if not handle.closed:
                    handle.close()
            print(json.dumps({"released": True, **result}), file=output, flush=True)
            if result["pending"]:
                raise RuntimeError("Spotify session disappeared before restoration; its previous "
                                   "volume remains in the private restoration journal for inspection.")
    if errors:
        raise RuntimeError(errors[0])


def main():
    from .windows_audio import SpotifyAudio

    if sys.argv[1:] not in ([], ["--inspect"], ["--restore"]):
        raise ValueError("Use no arguments, --inspect or --restore; no app/path/volume overrides.")
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError("LOCALAPPDATA is missing; Spotify was not changed.")
    directory = Path(local) / "Verona" / "spotify-duck"
    if sys.argv[1:] == ["--inspect"]:
        rows = DuckingState(directory / "restore.json").read()
        print(json.dumps({"savedSessions": len(rows),
                          "speaking": occupied(directory, cleanup=False) if directory.exists() else False}))
        return
    backend = SpotifyAudio()
    try:
        if sys.argv[1:] == ["--restore"]:
            directory.mkdir(parents=True, exist_ok=True)
            with locked(directory / "state.lock"):
                if occupied(directory):
                    raise RuntimeError("Verona speech is active; early Spotify restoration is blocked.")
                with backend.sessions() as sessions:
                    result = DuckingState(directory / "restore.json").update(sessions, False)
            print(json.dumps(result))
            if result["pending"]:
                raise RuntimeError("Saved Spotify sessions are unavailable; original volumes remain "
                                   "saved. Inspect before another explicit restoration attempt.")
        else:
            run_guardian(directory, backend)
    finally:
        backend.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Spotify ducking failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
