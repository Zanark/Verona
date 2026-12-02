"""OS-held per-style locks, shared by every updated physical head."""

import errno
import os
import sys
import threading

from .local_voices import is_local_voice, voice_metadata


def ensure_compatible_heads():
    from .agent import AgentError, call, descriptor_process_state, read_descriptor, session_path

    paths = list(session_path("inventory").parent.glob("*.json"))
    if len(paths) > 64:
        raise RuntimeError("Too many head descriptors to verify voice ownership.")
    for path in paths:
        descriptor = read_descriptor(path)
        try:
            status = call(descriptor, {"action": "status"}, timeout=.8)
        except AgentError as error:
            if (error.code not in {"connection-refused", "connect-timeout", "connect-failed"}
                    or descriptor_process_state(descriptor["pid"]) != "exited"):
                raise
            print(f"Exited head {path.stem} cannot reserve a voice; descriptor retained.",
                  file=sys.stderr, flush=True)
            continue
        if status.get("voiceOwnership") != 1:
            raise RuntimeError("A running head predates exclusive voices. Coordinate its explicit "
                               "close/upgrade; no head was restarted and no voice was substituted.")


class VoiceOwner:
    def __init__(self, voices, requested=None):
        from .agent import session_path

        self.directory = session_path("inventory").parent.parent / "voice-locks"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.names = {row["name"] for row in voices if is_local_voice(row["name"])}
        self.ids = {row["name"]: row["id"] for row in voice_metadata()}
        self.lock = threading.RLock()
        self.slots = {}
        self.handles = {}
        self.closed = False
        if requested is not None:
            self.reserve("selected", requested)
            return
        for voice in voices:
            if voice["name"] not in self.names:
                continue
            try:
                self.reserve("selected", voice["name"])
                return
            except BlockingIOError:
                continue
        raise BlockingIOError("All installed Kokoro voices are reserved by other heads.")

    @property
    def voice(self):
        with self.lock:
            return self.slots.get("selected")

    @property
    def voices(self):
        with self.lock:
            return sorted(self.handles)

    def reserve(self, slot, voice):
        if slot not in {"selected", "clip", "preview", "pending"}:
            raise ValueError("Unknown voice ownership slot.")
        if not isinstance(voice, str) or voice not in self.names:
            raise ValueError("Choose an installed Kokoro voice; no voice was substituted.")
        with self.lock:
            if self.closed:
                raise RuntimeError("This head's voice ownership is closed.")
            if voice not in self.handles:
                handle = (self.directory / f"{self.ids[voice]}.lock").open("a+b")
                try:
                    if handle.tell() == 0:
                        handle.write(b"\0")
                        handle.flush()
                    handle.seek(0)
                    if os.name == "nt":
                        import msvcrt
                        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError as error:
                    handle.close()
                    if error.errno in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                        raise BlockingIOError(
                            f"{voice} is reserved by another head; choose an unused voice.") from error
                    raise
                self.handles[voice] = handle
            self.slots[slot] = voice
            self._release_unused()

    def clear(self, slot):
        with self.lock:
            self.slots.pop(slot, None)
            self._release_unused()

    def _release_unused(self):
        for name in set(self.handles) - set(self.slots.values()):
            self.handles.pop(name).close()

    def close(self):
        with self.lock:
            self.closed = True
            self.slots.clear()
            self._release_unused()
