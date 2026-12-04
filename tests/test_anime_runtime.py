import hashlib
import json
from pathlib import Path
import subprocess
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import numpy as np

from scripts.anime_claire import anime_warp, assemble
from verona.anime import prepare_anime
from verona.engine import Clip, QUANTIZATION, pack_positions


class AnimeRuntimeTests(unittest.TestCase):
    def engine(self):
        rest = np.array([[-5., 146.1, 3.], [5., 146.1, 3.],
                         [5., 150.9, 3.], [-5., 150.9, 3.]])
        center, scale = np.array([0., 146., 0.]), 15.
        motion = b"".join(pack_positions(rest + [x, 0, 0], center, scale) for x in (0., .1))
        clip = Clip("fixture", b"fixture-audio", motion,
                    {"frames": 2, "vertices": 4, "generationSeconds": .1, "motionBytes": len(motion)})
        return SimpleNamespace(
            identity="Claire v2.3.1", neutral=rest, center=center, scale=scale,
            triangles=np.array([[0, 1, 2], [0, 2, 3]], dtype="<u4"),
            edges=np.array([[0, 1], [1, 2], [2, 3], [3, 0]], dtype="<u4"),
            mesh_metadata={}, generate=Mock(return_value=clip))

    def test_adapter_reuses_authored_parts_and_complete_pose_binding(self):
        engine = self.engine()
        original = engine.generate
        authored, faces, _, receipt = assemble(engine.neutral, engine.triangles)
        prepare_anime(engine)
        meta = engine.mesh_metadata
        self.assertEqual(meta["vertices"], 4 + receipt["detailVertices"])
        self.assertEqual(meta["bytes"], len(engine.mesh_bytes))
        self.assertEqual(meta["eyes"]["vertices"], receipt["eyeVertices"])
        self.assertEqual(meta["hair"]["vertices"], receipt["hairVertices"])
        self.assertEqual(meta["triangles"] + meta["eyes"]["triangles"] + meta["hair"]["triangles"], len(faces))
        for name, count in (("skin", meta["vertices"]), ("eyes", meta["eyes"]["vertices"]),
                            ("hair", meta["hair"]["vertices"])):
            paint = np.frombuffer(engine.mesh_bytes, "<f4", count*4, meta["anime"]["paintOffsets"][name])
            self.assertTrue(np.isfinite(paint).all())
        stop = threading.Event()
        clip = engine.generate("speech", "happy", .2, stop, expression_gain=2)
        original.assert_called_once_with("speech", "happy", .2, stop, expression_gain=2)
        self.assertEqual(clip.audio, b"fixture-audio")
        self.assertEqual(clip.id, "fixture")
        self.assertEqual(len(clip.motion), 2*meta["vertices"]*6)
        self.assertEqual(clip.metadata["motionBytes"], len(clip.motion))
        self.assertEqual(clip.metadata["motionSha256"], hashlib.sha256(clip.motion).hexdigest())
        source = np.frombuffer(original.return_value.motion, "<i2").reshape(2, 4, 3)
        result = np.frombuffer(clip.motion, "<i2").reshape(2, meta["vertices"], 3)
        np.testing.assert_array_equal(result[:, :4], source)
        for i in range(2):
            world = source[i]/QUANTIZATION*engine.scale+engine.center
            expected = authored(world, styled=False, include_hair=False)[4+receipt["eyeVertices"]:]
            packed = pack_positions(expected, engine.center, engine.scale)
            self.assertEqual(result[i, 4:].tobytes(), packed)
        stop.set()
        with self.assertRaisesRegex(RuntimeError, "Speech request was cancelled"):
            engine.generate("speech", stop=stop)

    def test_wrong_neural_identity_rejects_before_preparation(self):
        with self.assertRaisesRegex(ValueError, "requires Claire"):
            prepare_anime(SimpleNamespace(identity="Mark v2.3"))

    def test_motion_outside_authored_map_bound_fails_instead_of_rendering(self):
        engine = self.engine()
        engine.generate.return_value = Clip(
            "fixture", b"fixture-audio",
            pack_positions(np.tile([20., 138., 3.], (4, 1)), engine.center, engine.scale), {})
        prepare_anime(engine)
        with self.assertRaisesRegex(ValueError, "three-centimeter displacement"):
            engine.generate("speech")

    def test_browser_fit_map_matches_authored_warp(self):
        samples = np.stack(np.meshgrid([-5., .08, 3., 6.], [131., 137.8, 140.2, 147.5, 151.],
                                       [-4., 0., 2.5, 5.]), axis=-1).reshape(-1, 3)
        module = (Path(__file__).resolve().parents[1] / "verona" / "web" / "anime-style.mjs").as_uri()
        result = subprocess.run(
            ["node", "--input-type=module", "-e",
             f"import {{animePoint}} from {json.dumps(module)};"
             "let s='';for await(const c of process.stdin)s+=c;"
             "process.stdout.write(JSON.stringify(JSON.parse(s).map(animePoint)));"],
            input=json.dumps(samples.tolist()), text=True, capture_output=True, check=True, timeout=15)
        np.testing.assert_allclose(json.loads(result.stdout), anime_warp(samples), atol=1e-10)


if __name__ == "__main__":
    unittest.main()
