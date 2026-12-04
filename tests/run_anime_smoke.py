"""Qualify Akari with one fixed public-safe line, an owned voice and isolated Edge."""

import argparse
import json
from pathlib import Path
import subprocess

from verona.agent_speech import SpeechWorker
from verona.engine import FaceEngine
from verona.speech import VoiceSettings, installed_voices
from verona.variants import prepare_variant
from verona.voice_ownership import VoiceOwner, ensure_compatible_heads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new directory; earlier receipts must not be overwritten.")
    args.output.mkdir(parents=True)
    engine = FaceEngine()
    prepare_variant(engine, "akari")
    (args.output / "mesh.bin").write_bytes(engine.mesh_bytes)
    (args.output / "mesh.json").write_text(json.dumps(engine.mesh_metadata), encoding="utf-8")
    ensure_compatible_heads()
    owner = VoiceOwner(installed_voices())
    worker = None
    try:
        worker = SpeechWorker()
        speech = worker.synthesize(
            "I am Akari. This is the anime head speaking through Verona.",
            owner.voice, worker.voices, VoiceSettings())
        clip = engine.generate(speech, "neutral")
        (args.output / "motion.bin").write_bytes(clip.motion)
        (args.output / "motion.json").write_text(json.dumps(clip.metadata), encoding="utf-8")
        (args.output / "audio.wav").write_bytes(clip.audio)
        subprocess.run(["node", str(Path(__file__).with_name("test_appearance_rendering.mjs")),
                        "--akari", "--real-mesh=" + str(args.output.resolve())],
                       check=True, timeout=180)
    finally:
        if worker is not None:
            worker.close()
        owner.close()


if __name__ == "__main__":
    main()
