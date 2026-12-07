"""Prepare and verify the M2 public GIFs from explicit isolated capture receipts."""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont


MODELS = ("claire", "mpfb", "mark", "reference-structure", "reference-shell", "male-sharp", "akari")


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def encode(frames, durations, target):
    samples_count = min(12, len(frames))
    width, height = frames[0].size
    swatch = Image.new("RGB", (width * samples_count, height))
    for i in range(samples_count):
        swatch.paste(frames[i * (len(frames) - 1) // max(1, samples_count - 1)], (i * width, 0))
    palette = swatch.quantize(colors=256)
    samples = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    samples[0].save(target, save_all=True, append_images=samples[1:], duration=durations,
                    loop=0, optimize=True, disposal=1)
    at = end = index = 0
    with Image.open(target) as gif:
        gif.seek(0)
        end = gif.info["duration"]
        for expected, duration in zip(samples, durations):
            while at >= end:
                index += 1
                gif.seek(index)
                end += gif.info["duration"]
            if ImageChops.difference(expected.convert("RGB"), gif.convert("RGB")).getbbox():
                raise RuntimeError(f"Encoded timeline differs at {at}ms: {target.name}")
            at += duration
        if end != at or index + 1 != gif.n_frames or gif.info.get("loop") != 0:
            raise RuntimeError(f"Lost duration/frame/loop metadata: {target.name}")
    return {"file": target.name, "sha256": digest(target), "bytes": target.stat().st_size,
            "dimensions": list(frames[0].size), "durationMs": at,
            "sourceSamples": len(frames), "everySampleMatchesEncodedTimeline": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--claire-capture", default="claire")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    entries = []
    for model in MODELS:
        directory = args.captures / (args.claire_capture if model == "claire" else model)
        receipt = json.loads((directory / "receipt.json").read_text(encoding="utf-8"))
        capture = json.loads((directory / "capture.json").read_text(encoding="utf-8"))
        if capture["errors"] or capture["external"]:
            raise RuntimeError("Capture contains renderer errors or external requests.")
        files = [(directory / capture["filename"], directory / "gif-verification.json")]
        for item in capture["hairstyles"]:
            child = json.loads((directory / item["capture"]).read_text(encoding="utf-8"))
            files.append((directory / child["filename"], directory / item["verification"]))
        for source, verification_path in files:
            verification = json.loads(verification_path.read_text(encoding="utf-8"))
            if (not verification["everySourceSampleMatchesEncodedTimeline"]
                    or digest(source) != verification["sha256"]):
                raise RuntimeError(f"Unverified or changed parent GIF: {source.name}")
            frames, durations = [], []
            with Image.open(source) as gif:
                for index in range(gif.n_frames):
                    gif.seek(index)
                    frame = gif.convert("RGB")
                    width = 900 if "hero" in source.name else 720 if "showcase" in source.name else 640
                    width = min(width, frame.width)
                    frames.append(frame.resize((width, round(frame.height * width / frame.width)),
                                               Image.Resampling.LANCZOS))
                    durations.append(gif.info["duration"])
            entry = encode(frames, durations, args.output / source.name)
            entry.update({"model": model, "kind": "sampled-production-renderer",
                          "parentSha256": digest(source), "captureSourceSha256": receipt["sourceSha256"],
                          "parentEncoderSourceSha256": verification["encoderSourceSha256"],
                          "motionBaseCommit": receipt["baseCommit"],
                          "voice": receipt["voice"], "audioPcmSha256": receipt["audioPcmSha256"],
                          "expressions": [{"name": clip["name"],
                              "motionSha256": clip["metadata"]["motionSha256"],
                              "identity": clip["metadata"]["identity"],
                              "effectiveGain": clip["metadata"]["effectiveExpressionGainSetting"]}
                              for clip in receipt["clips"]],
                          "syntheticText": "Explicit fixed synthetic greeting; hero uses its labelled fictional dialogue.",
                          "limits": receipt["limits"]})
            entries.append(entry)

    font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 22)
    sequences = {
        "manager": ("manager-shared.png", "manager-workspace.png", "manager-controls.png", "manager-appearance.png"),
        "resources": ("manager-performance.png", "manager-performance-details.png",
                      "manager-performance-expanded.png", "manager-performance-expanded-360.png"),
        "controls": ("controls.png", "controls-opacity-25.png", "controls-opacity-100.png"),
    }
    for kind, names in sequences.items():
        directory = args.captures / ("menu-showcase" if kind == "controls" else "manager-final")
        frames = []
        for name in names:
            with Image.open(directory / name) as image:
                image = image.convert("RGBA")
                if kind == "controls":
                    backing = Image.new("RGBA", image.size)
                    draw = ImageDraw.Draw(backing)
                    for y in range(0, image.height, 20):
                        for x in range(0, image.width, 20):
                            draw.rectangle((x, y, x + 19, y + 19),
                                           fill="#ccd6e2" if (x // 20 + y // 20) % 2 else "#536a83")
                    image = Image.alpha_composite(backing, image).convert("RGB")
                    image = image.resize((760, round(image.height * 760 / image.width)),
                                         Image.Resampling.LANCZOS)
                else:
                    image = image.convert("RGB")
                image.thumbnail((1000, 800), Image.Resampling.LANCZOS)
                size = (800, 620) if kind == "controls" else (1040, 900)
                frame = Image.new("RGB", size, "#081018")
                frame.paste(image, ((size[0]-image.width)//2, 55))
                draw = ImageDraw.Draw(frame)
                draw.text((20, 12), "VERONA / " + kind.upper(), font=font, fill="#6ef5db")
                caption = ("Owned UI fixture / authored checkerboard / no desktop capture"
                           if kind == "controls" else
                           "Production UI fixture / illustrative data / no desktop capture")
                draw.text((20, size[1]-45), caption,
                          font=font, fill="#b7cacc")
                frames.append(frame)
        entry = encode(frames, [2500] * len(frames), args.output / f"showcase-vr127-{kind}.gif")
        entry.update({"kind": "production-ui-fixture", "sources": list(names),
                      "sourceSha256": {name: digest(directory / name) for name in names},
                      "limits": "Actual production UI/owned fixture. Illustrative head/metrics, not live-machine measurements. Native controls use capture-only mode, not the complete regression suite."})
        entries.append(entry)

    for start in range(0, len(entries), 5):
        group = entries[start:start+5]
        sheet = Image.new("RGB", (960, len(group)*410), "#17232f")
        draw = ImageDraw.Draw(sheet)
        for row, entry in enumerate(group):
            draw.text((8, row*410+4), entry["file"], font=font, fill="white")
            with Image.open(args.output / entry["file"]) as gif:
                for col, fraction in enumerate((0, .35, .7)):
                    gif.seek(int((gif.n_frames-1)*fraction))
                    thumb = gif.convert("RGB")
                    thumb.thumbnail((315, 370), Image.Resampling.LANCZOS)
                    sheet.paste(thumb, (col*320+(320-thumb.width)//2, row*410+35))
        sheet.save(args.output / f"review-{start//5+1}.png")
    (args.output / "gallery-vr127-provenance.json").write_text(json.dumps({
        "milestone": 2, "milestoneDate": "2026-12-07", "timezone": "Asia/Kolkata",
        "createdAt": datetime.now().astimezone().isoformat(),
        "gifs": entries, "totalBytes": sum(entry["bytes"] for entry in entries),
        "scope": "Fresh current production renderer and explicitly labelled production-UI fixtures.",
        "limits": "Silent sampled GIFs, not runtime FPS, audio, word-aligned captions, human likeness/listening/phonetic acceptance or proof of nonvisual OS/lifecycle behavior."
    }, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"gifs": len(entries), "output": str(args.output.resolve())}))


if __name__ == "__main__":
    main()
