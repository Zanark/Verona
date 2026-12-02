"""Explicit offline audition export; never uses a running head or conversation."""

import argparse
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import time

from .agent_speech import SpeechWorker
from .local_voices import is_local_voice
from .speech import VoiceSettings


SAMPLE = ("Hello, I'm one of Verona's local voices. "
          "A quiet morning, a bright idea, and a little curiosity. What shall we build next?")


def render(rows: list[dict], created: str) -> str:
    cards = []
    for row in rows:
        name, culture = html.escape(row["name"]), html.escape(row["culture"])
        if "error" in row:
            player = f'<p class="error" role="alert">Unavailable: {html.escape(row["error"])}</p>'
        else:
            player = (f'<audio controls preload="none" src="{row["file"]}" '
                      f'aria-label="Listen to {name}"></audio>'
                      f'<small>{row["seconds"]:.1f} seconds &middot; '
                      f'{row["generationSeconds"]:.1f}s preparation</small>')
        engine = "Kokoro INT8" if is_local_voice(row["name"]) else "Windows System.Speech"
        cards.append(f'<article><h2>{name}</h2><p>{culture} &middot; {engine}</p>{player}</article>')
    failures = sum("error" in row for row in rows)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src 'self'; base-uri 'none'">
<title>Verona | Local voice listening room</title>
<style>
:root{{color-scheme:dark;font:16px/1.5 "Segoe UI",sans-serif;background:#0b1520;color:#e5f4f4}}
body{{max-width:1180px;margin:auto;padding:32px 20px}}h1{{font-size:clamp(28px,5vw,52px);line-height:1.1}}
header p{{max-width:76ch;color:#b9cdd5}}blockquote{{margin:24px 0;padding:20px;border-left:3px solid #6be3d3;background:#152838}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:16px}}
article{{padding:20px;border:1px solid #4d738366;border-radius:16px;background:linear-gradient(135deg,#20394b,#12232f)}}
h2{{font-size:19px;margin:0}}article p,small{{color:#b4cad3}}audio{{width:100%;margin:12px 0}}small{{display:block}}
button{{font:inherit;background:#204e59;color:white;border:1px solid #70c4c6;border-radius:8px;padding:8px 18px;cursor:pointer}}
.error,#playback-error{{color:#ffb6a5}}footer{{margin-top:24px;color:#b4cad3;font-size:13px}}[hidden]{{display:none!important}}
</style><header><p>VERONA &middot; OFFLINE AUDITION</p><h1>Your local voice listening room</h1>
<p>{len(rows)} available voices inventoried &middot; {len(rows)-failures} samples exported &middot; {failures} failures.
Every voice uses the same fixed line and neutral speed/EQ. Nothing plays automatically.
Playing a new sample pauses the previous one.</p><blockquote>{html.escape(SAMPLE)}</blockquote>
<button id="stop" type="button">Stop playback</button><p id="playback-error" role="alert" hidden></p></header>
<main>{''.join(cards)}</main>
<footer>Created {html.escape(created)}. This is the current installed English catalog, not a record of every voice
ever selected in a chat. Earlier technical qualification covered all 28 Kokoro styles; it did not establish
listening acceptance or perceptual uniqueness. Preparation time is not playback latency.
These explicitly requested synthetic WAV exports are separate from Verona's RAM-only runtime speech.
No head settings, recordings, transcripts or cloud services were used. Keep the report and its WAV files together.</footer>
<script>
const players=[...document.querySelectorAll('audio')],error=document.getElementById('playback-error');
for(const player of players){{
  player.addEventListener('play',()=>{{for(const other of players)if(other!==player)other.pause();error.hidden=true;}});
  player.addEventListener('error',()=>{{error.textContent='Cannot play '+player.getAttribute('aria-label')+'. Keep the WAV files beside this report.';error.hidden=false;}});
}}
document.getElementById('stop').onclick=()=>{{for(const player of players){{player.pause();player.currentTime=0;}}}};
</script></html>"""


def export_report(output: Path, worker_factory=SpeechWorker) -> list[dict]:
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    created = datetime.now(timezone.utc).isoformat()
    worker = worker_factory()
    try:
        # Windows first, then one lazy Kokoro model shared by every local style.
        voices = sorted(worker.voices, key=lambda voice: (is_local_voice(voice["name"]), voice["name"]))
        for index, voice in enumerate(voices, 1):
            row = {"name": voice["name"], "culture": voice["culture"]}
            started = time.monotonic()
            try:
                speech = worker.synthesize(SAMPLE, voice["name"], worker.voices, VoiceSettings())
                filename = f"voice-{index:02}.wav"
                (output / filename).write_bytes(speech.wav)
                row.update(file=filename, seconds=len(speech.pcm) / 32000,
                           generationSeconds=time.monotonic() - started,
                           sha256=hashlib.sha256(speech.wav).hexdigest())
            except (OSError, RuntimeError, ValueError) as error:
                row["error"] = str(error)
            rows.append(row)
            (output / "manifest.json").write_text(json.dumps(
                {"created": created, "sample": SAMPLE, "voices": rows}, indent=2), encoding="utf-8")
            (output / "index.html").write_text(render(rows, created), encoding="utf-8")
            print(f"{index}/{len(voices)} {voice['name']}: {'FAILED: ' + row['error'] if 'error' in row else 'exported'}",
                  flush=True)
    finally:
        worker.close()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="NEW private directory for HTML and synthetic WAVs.")
    args = parser.parse_args()
    rows = export_report(args.output)
    if any("error" in row for row in rows):
        raise SystemExit("Some voices failed; inspect the retained report. No voice was substituted.")
    print(str((args.output / "index.html").resolve()))


if __name__ == "__main__":
    main()
