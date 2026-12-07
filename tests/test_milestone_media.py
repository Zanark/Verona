import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

HAS_PILLOW = importlib.util.find_spec("PIL") is not None
if HAS_PILLOW:
    from PIL import Image

    from scripts.milestone_media import encode
    from scripts.model_gallery import encode as encode_capture


@unittest.skipUnless(HAS_PILLOW, "Pillow is an optional media-authoring dependency")
class MilestoneMediaTests(unittest.TestCase):
    def test_public_timeline_preserves_sample_durations_and_pixels(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "sample.gif"
            result = encode([Image.new("RGB", (20, 20), color)
                             for color in ("red", "blue", "green")], [100, 230, 120], target)
            self.assertEqual(result["durationMs"], 450)
            self.assertTrue(result["everySampleMatchesEncodedTimeline"])
            with Image.open(target) as gif:
                self.assertEqual(gif.n_frames, 3)
                self.assertEqual(gif.info["loop"], 0)

    def test_merged_identical_frames_keep_the_full_hold(self):
        with tempfile.TemporaryDirectory() as directory:
            frame = Image.new("RGB", (20, 20), "red")
            result = encode([frame, frame.copy()], [100, 200], Path(directory) / "hold.gif")
            self.assertEqual(result["durationMs"], 300)
            self.assertEqual(result["sourceSamples"], 2)

    def test_capture_palette_keeps_details_absent_from_middle_sample(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index in range(3):
                image = Image.new("RGB", (800, 920), "cyan")
                if index != 1:
                    image.paste("red", (400, 460, 410, 461))
                image.save(root / f"{index}.png")
            (root / "capture.json").write_text(json.dumps({
                "model": "claire", "filename": "detail.gif", "dimensions": [800, 920],
                "clips": [{"name": "hero", "duration": .3,
                           "images": ["0.png", "1.png", "2.png"]}], "views": ["FaceMesh"]
            }), encoding="utf-8")
            encode_capture(root)
            with Image.open(root / "detail.gif") as gif:
                self.assertEqual(gif.convert("RGB").getpixel((405, 460)), (255, 0, 0))

    def test_public_palette_preserves_thin_optics(self):
        with tempfile.TemporaryDirectory() as directory:
            frame = Image.new("RGB", (800, 920), "cyan")
            frame.paste("red", (400, 460, 410, 461))
            target = Path(directory) / "optics.gif"
            encode([frame, Image.new("RGB", frame.size, "cyan")], [100, 100], target)
            with Image.open(target) as gif:
                self.assertEqual(gif.convert("RGB").getpixel((405, 460)), (255, 0, 0))


if __name__ == "__main__":
    unittest.main()
