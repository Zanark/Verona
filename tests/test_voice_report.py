import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from verona.speech import Speech, VoiceSettings, package_pcm
from verona.voice_report import SAMPLE, export_report


class VoiceReportTests(unittest.TestCase):
    def test_isolated_export_keeps_failures_visible_and_reuses_one_worker(self):
        class Worker:
            voices = [{"name": "Kokoro Michael", "culture": "en-US", "style": "male"},
                      {"name": "<Kokoro & fixture>", "culture": "en-GB", "style": "female"},
                      {"name": "Broken fixture", "culture": "en-US", "style": "male"}]
            calls = []
            closed = False

            def synthesize(self, text, voice, voices, settings):
                self.calls.append((text, voice, settings))
                if voice == "Broken fixture":
                    raise RuntimeError("Unavailable <fixture>")
                pcm = b"\1\0" * 1600
                return Speech(package_pcm(pcm), pcm, voice)

            def close(self):
                self.closed = True

        worker = Worker()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "voices"
            with contextlib.redirect_stdout(io.StringIO()):
                rows = export_report(output, lambda: worker)
            self.assertTrue(worker.closed)
            self.assertEqual(len(worker.calls), 3)
            self.assertTrue(all(call[0] == SAMPLE and call[2] == VoiceSettings()
                                for call in worker.calls))
            self.assertEqual(worker.calls[-1][1], "Kokoro Michael")
            self.assertEqual(len(list(output.glob("*.wav"))), 2)
            self.assertEqual(rows[1]["error"], "Unavailable <fixture>")
            self.assertEqual(json.loads((output / "manifest.json").read_text())["voices"], rows)
            page = (output / "index.html").read_text()
            self.assertIn("&lt;Kokoro &amp; fixture&gt;", page)
            self.assertIn("Unavailable &lt;fixture&gt;", page)
            self.assertEqual(page.count("<audio controls"), 2)
            self.assertNotIn("autoplay", page)
            with self.assertRaises(FileExistsError):
                export_report(output, lambda: self.fail("Existing report must not be overwritten."))
