from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from verona.agent import AgentError
from verona.local_voices import voice_metadata
from verona.voice_ownership import VoiceOwner, ensure_compatible_heads


class VoiceOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.environment = patch.dict(os.environ, {"LOCALAPPDATA": self.directory.name})
        self.environment.start()
        self.owners = []

    def tearDown(self):
        for owner in self.owners:
            owner.close()
        self.environment.stop()
        self.directory.cleanup()

    def owner(self, requested=None):
        owner = VoiceOwner(voice_metadata(), requested)
        self.owners.append(owner)
        return owner

    def test_simultaneous_heads_have_one_winner_and_rejection_preserves_selection(self):
        barrier = threading.Barrier(2)
        def claim():
            barrier.wait(timeout=3)
            try:
                return self.owner("Kokoro Heart")
            except BlockingIOError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: claim(), range(2)))
        self.assertEqual(sum(owner is not None for owner in results), 1)
        other = self.owner("Kokoro Bella")
        with self.assertRaisesRegex(BlockingIOError, "another head"):
            other.reserve("selected", "Kokoro Heart")
        self.assertEqual(other.voice, "Kokoro Bella")
        self.assertEqual(other.voices, ["Kokoro Bella"])

    def test_automatic_selection_skips_locked_styles_and_never_uses_windows(self):
        first = self.owner()
        second = self.owner()
        self.assertNotEqual(first.voice, second.voice)
        with self.assertRaisesRegex(ValueError, "Kokoro"):
            self.owner("Microsoft Hazel Desktop")

    def test_cached_and_pending_audio_keep_old_voice_until_last_reference_released(self):
        head = self.owner("Kokoro Heart")
        head.reserve("clip", "Kokoro Heart")
        head.reserve("preview", "Kokoro Bella")
        head.reserve("pending", "Kokoro Michael")
        head.reserve("selected", "Kokoro Emma")
        self.assertEqual(len(head.voices), 4)
        for name in ("Kokoro Heart", "Kokoro Bella", "Kokoro Michael"):
            with self.assertRaises(BlockingIOError):
                self.owner(name)
        head.clear("pending")
        self.owner("Kokoro Michael")
        head.clear("clip")
        self.owner("Kokoro Heart")
        head.clear("preview")
        self.owner("Kokoro Bella")
        self.assertEqual(head.voices, ["Kokoro Emma"])

    def test_process_crash_releases_lock_without_descriptor_or_lock_file_deletion(self):
        source = ("from verona.voice_ownership import VoiceOwner;"
                  "from verona.local_voices import voice_metadata;"
                  "o=VoiceOwner(voice_metadata(),'Kokoro Heart');"
                  "print('ready',flush=True);input()")
        child = subprocess.Popen([sys.executable, "-c", source], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), "ready")
            with self.assertRaises(BlockingIOError):
                self.owner("Kokoro Heart")
            child.terminate()
            child.communicate(timeout=10)
            head = self.owner("Kokoro Heart")
            self.assertEqual(head.voice, "Kokoro Heart")
            self.assertTrue((head.directory / "af_heart.lock").is_file())
        finally:
            if child.poll() is None:
                child.terminate()
            child.communicate(timeout=10)

    def test_legacy_or_unknown_owner_blocks_unsafe_adoption(self):
        path = Path(self.directory.name) / "old.json"
        descriptor = {"pid": 42}
        with (patch.object(Path, "glob", return_value=[path]),
              patch("verona.agent.read_descriptor", return_value=descriptor),
              patch("verona.agent.call", return_value={"ready": True, "voice": "Kokoro Heart"})):
            with self.assertRaisesRegex(RuntimeError, "predates"):
                ensure_compatible_heads()
        with (patch.object(Path, "glob", return_value=[path]),
              patch("verona.agent.read_descriptor", return_value=descriptor),
              patch("verona.agent.call", side_effect=AgentError("connection-refused", "fixture")),
              patch("verona.agent.descriptor_process_state", return_value="unknown")):
            with self.assertRaises(AgentError):
                ensure_compatible_heads()

    def test_confirmed_exited_legacy_owner_is_reported_but_descriptor_retained(self):
        path = Path(self.directory.name) / "old.json"
        path.write_text("fixture")
        with (patch.object(Path, "glob", return_value=[path]),
              patch("verona.agent.read_descriptor", return_value={"pid": 42}),
              patch("verona.agent.call", side_effect=AgentError("connection-refused", "fixture")),
              patch("verona.agent.descriptor_process_state", return_value="exited")):
            ensure_compatible_heads()
        self.assertEqual(path.read_text(), "fixture")

    def test_face_startup_failure_releases_preallocated_voice(self):
        from verona.server import create_state
        with (patch("verona.server.installed_voices", return_value=voice_metadata()),
              patch("verona.agent_speech.SpeechWorker") as worker,
              patch("verona.engine.FaceEngine", side_effect=RuntimeError("fixture"))):
            with self.assertRaisesRegex(RuntimeError, "fixture"):
                create_state()
            worker.return_value.close.assert_called_once()
        self.assertEqual(self.owner("Kokoro Heart").voice, "Kokoro Heart")

    def test_browser_head_owns_one_reusable_worker_until_server_close(self):
        from verona.server import create_state, LocalServer
        with (patch("verona.server.installed_voices", return_value=voice_metadata()),
              patch("verona.agent_speech.SpeechWorker") as worker,
              patch("verona.engine.FaceEngine")):
            state = create_state()
        self.assertIs(state.synthesizer, worker.return_value.synthesize)
        self.assertIs(state.speech_worker, worker.return_value)
        server = LocalServer(0, state)
        server.server_close()
        worker.return_value.close.assert_called_once()
        self.assertIsNone(state.speech_worker)
        self.assertEqual(self.owner("Kokoro Heart").voice, "Kokoro Heart")
