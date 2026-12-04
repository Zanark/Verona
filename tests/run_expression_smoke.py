"""Compare real neural expressions over one fixed, public-safe WAV in muted Edge."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import wave

from verona.engine import FaceEngine
from verona.speech import SAMPLE_RATE, Speech

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", type=Path, required=True,
                        help="An explicitly exported public-safe qualification WAV, never conversation.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    audio = args.audio.read_bytes()
    with wave.open(io.BytesIO(audio), "rb") as source:
        if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, SAMPLE_RATE):
            raise ValueError("The fixed WAV must be mono 16-bit 16kHz PCM.")
        pcm = source.readframes(source.getnframes())
    speech = Speech(audio, pcm, "Fixed public-safe qualification fixture")
    engine = FaceEngine()
    (args.output / "mesh.bin").write_bytes(engine.mesh_bytes)
    (args.output / "mesh.json").write_text(json.dumps(engine.mesh_metadata), encoding="utf-8")
    reports = {}
    neutral = None
    for expression in ("neutral", "happy", "cheekiness"):
        clip = engine.generate(speech, expression, .35, expression_gain=4)
        metadata = clip.metadata
        if (metadata["expression"] != expression or metadata["expressionStrength"] != .35
                or metadata["expressionGainSetting"] != 4
                or metadata["audioPcmSha256"] != hashlib.sha256(pcm).hexdigest()):
            raise AssertionError("Expression settings or fixed audio changed during generation.")
        positions = np.frombuffer(clip.motion, dtype="<i2").astype(np.float64)
        if neutral is None:
            neutral = positions
        difference = (positions - neutral).reshape(-1, 3) * engine.scale / metadata["quantization"]
        maximum = float(np.max(np.linalg.norm(difference, axis=1)))
        if expression != "neutral" and maximum <= 0:
            raise AssertionError("Explicit conditioning produced no distinct neural geometry.")
        reports[expression] = {**metadata, "maximumNeutralRelativeDistanceCm": maximum}
        (args.output / f"{expression}.bin").write_bytes(clip.motion)
    if len({row["motionSha256"] for row in reports.values()}) != len(reports):
        raise AssertionError("Distinct expressions unexpectedly share a complete motion clip.")
    (args.output / "expressions.json").write_text(json.dumps(reports, indent=2), encoding="utf-8")
    subprocess.run(["node", str(Path(__file__).with_name("test_appearance_rendering.mjs")),
                    "--expressions", "--cosmetics-only", "--real-mesh=" + str(args.output.resolve())],
                   check=True, timeout=180)
    print(json.dumps({name: {"frames": row["frames"], "motionSha256": row["motionSha256"],
                            "maximumNeutralRelativeDistanceCm": row["maximumNeutralRelativeDistanceCm"]}
                      for name, row in reports.items()}))


if __name__ == "__main__":
    main()
