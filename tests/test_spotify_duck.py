from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from verona.spotify_duck import DuckingState, run_guardian


class Session:
    def __init__(self, value=.72, key="spotify-session", active=True):
        self.value, self.key, self.active = value, key, active
        self.writes = []

    def get_volume(self):
        return self.value

    def set_volume(self, value):
        self.writes.append(value)
        self.value = value


class StateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = DuckingState(Path(self.temp.name) / "restore.json")

    def test_default_ten_percent_then_previous_volume_and_new_sessions(self):
        first = Session(.72)
        second = Session(.31, "new-session")
        self.state.update([first], True)
        self.state.update([first, second], True)
        self.state.update([first, second], False)
        self.assertEqual(first.writes, [.1, .72])
        self.assertEqual(second.writes, [.1, .31])
        self.assertEqual(self.state.read(), {})

    def test_quiet_inactive_and_user_override_are_not_raised_or_overwritten(self):
        quiet, inactive, manual = Session(.02, "quiet"), Session(.8, "idle", False), Session(.9, "manual")
        self.state.update([quiet, inactive, manual], True)
        manual.value = .4
        self.state.update([quiet, inactive, manual], True)
        self.state.update([quiet, inactive, manual], False)
        self.assertEqual(quiet.writes, [])
        self.assertEqual(inactive.writes, [])
        self.assertEqual(manual.writes, [.1])
        self.assertEqual(manual.value, .4)

    def test_failed_apply_keeps_original_until_checked_cleanup(self):
        session = Session()
        original_set = session.set_volume
        session.set_volume = lambda value: (_ for _ in ()).throw(OSError("fixture set failed"))
        with self.assertRaisesRegex(OSError, "fixture set failed"):
            self.state.update([session], True)
        self.assertEqual(self.state.read()[session.key]["original"], .72)
        session.set_volume = original_set
        self.state.update([session], False)
        self.assertEqual(session.writes, [])
        self.assertEqual(self.state.read(), {})

    def test_disappeared_session_retains_recovery_without_touching_an_unrelated_session(self):
        original, unrelated = Session(), Session(.8, "different")
        self.state.update([original], True)
        self.assertEqual(self.state.update([unrelated], False)["pending"], 1)
        self.assertEqual(unrelated.writes, [])
        self.state.update([original], False)
        self.assertEqual(original.value, .72)

    def test_corrupt_state_blocks_before_audio_mutation(self):
        self.state.path.write_text('{"version":1,"sessions":{"bad":{"original":2}}}', encoding="utf-8")
        session = Session()
        with self.assertRaises(ValueError):
            self.state.update([session], True)
        self.assertEqual(session.writes, [])

    def test_live_global_retarget_preserves_original_and_manual_override(self):
        session = Session()
        self.state.update([session], True)
        self.state.update([session], True, .2)
        self.state.update([session], True, 1)
        self.state.update([session], True, 0)
        self.state.update([session], False)
        self.assertEqual(session.writes, [.1, .2, .72, 0, .72])
        self.state.update([session], True)
        session.value = .3
        self.state.update([session], True, .2)
        self.state.update([session], False)
        self.assertEqual(session.value, .3)

    def test_uncertain_retarget_restores_both_possible_native_outcomes(self):
        for mutation_occurred in (False, True):
            session = Session()
            self.state.update([session], True)
            original_set = session.set_volume
            def failing_set(value):
                if mutation_occurred:
                    original_set(value)
                raise OSError("Unconfirmed native retarget.")
            session.set_volume = failing_set
            with self.assertRaisesRegex(OSError, "Unconfirmed"):
                self.state.update([session], True, .2)
            self.assertEqual(self.state.read()[session.key]["levels"], [.1, .2])
            session.set_volume = original_set
            self.state.update([session], False)
            self.assertEqual(session.value, .72)

    def test_legacy_five_percent_journal_restores_without_assuming_new_default(self):
        self.state.path.write_text(json.dumps({"version": 1, "sessions": {
            "spotify-session": {"original": .72, "applied": True, "overridden": False}}}))
        session = Session(.05)
        self.state.update([session], False)
        self.assertEqual(session.writes, [.72])


class FileBackend:
    def __init__(self, directory):
        self.path = Path(directory) / "fake-volume.json"

    @contextmanager
    def sessions(self):
        backend = self

        class FileSession(Session):
            def __init__(self):
                super().__init__(json.loads(backend.path.read_text())["volume"])

            def set_volume(self, value):
                super().set_volume(value)
                backend.path.write_text(json.dumps({"volume": value}))

        yield [FileSession()]


class GuardianTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.backend = FileBackend(self.root)
        self.backend.path.write_text('{"volume":0.83}')

    def start_guardian(self):
        process = subprocess.Popen([sys.executable, __file__, "--fixture", str(self.root)],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True,
                                   env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])})
        self.addCleanup(self.cleanup_process, process)
        received = queue.Queue()
        threading.Thread(target=lambda: received.put(process.stdout.readline()), daemon=True).start()
        line = received.get(timeout=8)
        if not line:
            self.fail(f"Fixture guardian exited before readiness: {process.stderr.read()}")
        self.assertEqual(json.loads(line), {"ready": True})
        return process

    @staticmethod
    def cleanup_process(process):
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=5)

    def scalar(self):
        return json.loads(self.backend.path.read_text())["volume"]

    def test_overlapping_heads_restore_only_after_last_pipe_closes(self):
        first, second = self.start_guardian(), self.start_guardian()
        self.assertEqual(self.scalar(), .1)
        output, error = first.communicate("stop\n", timeout=8)
        self.assertEqual(first.returncode, 0, error)
        self.assertTrue(json.loads(output)["released"])
        self.assertEqual(self.scalar(), .1)
        output, error = second.communicate("", timeout=8)
        self.assertEqual(second.returncode, 0, error)
        self.assertEqual(json.loads(output)["restored"], 1)
        self.assertEqual(self.scalar(), .83)

    def test_exited_guardian_lock_does_not_block_surviving_head_restoration(self):
        first, second = self.start_guardian(), self.start_guardian()
        first.kill()
        first.communicate(timeout=5)
        output, error = second.communicate("", timeout=8)
        self.assertEqual(second.returncode, 0, error)
        self.assertEqual(json.loads(output)["restored"], 1)
        self.assertEqual(self.scalar(), .83)

    def test_guardian_own_pipe_eof_restores_without_another_process(self):
        process = self.start_guardian()
        _, error = process.communicate("", timeout=8)
        self.assertEqual(process.returncode, 0, error)
        self.assertEqual(self.scalar(), .83)

    def test_hung_caller_is_bounded_and_restores_before_reporting_timeout(self):
        class NeverEnds:
            def readline(self, _limit):
                threading.Event().wait(1)
                return ""

        with patch("verona.spotify_duck.MAXIMUM_SECONDS", .01):
            with self.assertRaisesRegex(TimeoutError, "lease timed out"):
                run_guardian(self.root, self.backend, source=NeverEnds(), output=io.StringIO())
        self.assertEqual(self.scalar(), .83)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture":
        run_guardian(sys.argv[2], FileBackend(sys.argv[2]))
    else:
        unittest.main()
