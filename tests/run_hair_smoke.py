"""Measure a separate warm head's renderer with the Manager's resource sampler."""

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

from verona.desktop import ELECTRON, ROOT, stop_desktop
from verona.mesh import claire_topology
from verona.resources import ResourceSampler, process_identity
from verona.server import LocalServer, create_state
from verona.speech import VoiceSettings


PROBE = """
window.hairQualification = {
  get renderer() { return renderer; },
  get state() { return {moving:renderer.hairPhysics.moving, raf, offset:[...renderer.hairPhysics.offset],
    tip:[...renderer.hairPhysics.tipOffset], twist:renderer.hairPhysics.twist,
    gravity:[-renderer.hairPhysics.previous[1]*.6,-renderer.hairPhysics.previous[7]*.45]}; },
  stopMotion() { idleLife.sample=()=>restingIdle;draw(); },
  freeze() {
    audio.pause(); preview.pause(); blinking?.setActive(false); idleLife?.setActive(false);
    cancelAnimationFrame(raf); raf=0;
  },
  capture(style) {
    this.freeze();
    const r=renderer, sample=r.hairPhysics.sample;
    r.setHairStyle(style);r.setPresentation("claire");r.setHairVisible(true);
    $("appearance").value="shaded";$("hair-physics").checked=true;r.hairPhysics.reset();
    let time=0;
    r.hairPhysics.sample=(_now,...args)=>sample.call(r.hairPhysics,time,...args);
    this.captureFrame=frame=>{
      time=frame*1000/60;
      const t=frame/60, smooth=v=>.5-.5*Math.cos(Math.PI*Math.max(0,Math.min(1,v)));
      const yaw=t<1?.65*smooth(t):t<1.5?.65:t<2.5?.65-1.3*smooth(t-1.5)
        :t<3.5?-.65*(1-smooth(t-2.5)):0;
      r.draw(0,0,{...restingIdle,yaw,pitch:yaw*.18,roll:yaw*.22});
      return {offset:[...r.hairPhysics.offset],tip:[...r.hairPhysics.tipOffset],twist:r.hairPhysics.twist};
    };
    this.endCapture=()=>{r.hairPhysics.sample=sample;r.hairPhysics.reset();};
  },
  start(enabled, movement) {
    this.freeze();
    $("hair-physics").checked=enabled;
    renderer.hairPhysics.reset();
    const begun=performance.now(), stats={frames:0, submit:[], intervals:[], peakSway:0};
    let last=null;
    idleLife={refresh(){},setActive(){},sample:()=>{
      const t=(performance.now()-begun)/1000;
      return {...restingIdle, id:movement ? "look" : "", moving:movement, yaw:movement ? .45*Math.sin(t*2*Math.PI/3) : 0,
        pitch:movement ? .12*Math.sin(t*2*Math.PI/5) : 0, roll:movement ? .06*Math.sin(t*2*Math.PI/4) : 0};
    }};
    const original=renderer.draw.bind(renderer);
    renderer.draw=(...args)=>{
      const before=performance.now();
      original(...args);
      if(stats.frames<7200) {
        stats.submit.push(performance.now()-before);
        if(last!==null)stats.intervals.push(before-last);
        stats.peakSway=Math.max(stats.peakSway, Math.hypot(...renderer.hairPhysics.offset),
          Math.hypot(...renderer.hairPhysics.tipOffset), Math.abs(renderer.hairPhysics.twist)*12);
      }
      stats.frames++; last=before;
    };
    this.finish=()=>{const queuedRAF=raf;this.freeze();renderer.draw=original;return {...stats,
      settling:renderer.hairPhysics.moving, queuedRAF};};
    draw();
  }
};
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=20)
    parser.add_argument("--checks-only", action="store_true")
    args = parser.parse_args()
    if args.output.exists() or not 12 <= args.seconds <= 60:
        parser.error("Use a new receipt directory and 12..60 measurement seconds per phase.")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True)
    with patch("verona.engine.claire_topology", side_effect=lambda neutral, scene, cache, fingerprint:
               claire_topology(neutral, scene, args.output / "derived-cache", fingerprint)):
        state = create_state()
    server = child = thread = None
    try:
        # Keep the one owned Kokoro worker warm, without playback or saved audio.
        if not args.checks_only:
            state.speech_worker.synthesize(
                "This is a local hair motion resource qualification.",
                state.voice_owner.voice, state.voices, VoiceSettings())
        probe = args.output / "hair-app.js"
        probe.write_text((ROOT / "verona" / "web" / "app.js").read_text(encoding="utf-8") + PROBE, encoding="utf-8")
        state.static["/app.js"] = (str(probe), "text/javascript; charset=utf-8")
        server = LocalServer(0, state)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05})
        thread.start()
        env = {key: os.environ[key] for key in
               ("SystemRoot", "WINDIR", "TEMP", "TMP", "USERPROFILE", "APPDATA",
                "LOCALAPPDATA", "PATH") if key in os.environ}
        env["VERONA_LOCAL_URL"] = server.url
        sampler = ResourceSampler()
        root = {"head:Qualification": process_identity(os.getpid())}
        readings = []
        with tempfile.TemporaryDirectory(prefix="hair-profile-", dir=args.output) as profile:
            with (args.output / "electron.log").open("w") as log:
                child = subprocess.Popen(
                    [str(ELECTRON), str(ROOT / "tests" / "hair_smoke.cjs"),
                     "--user-data-dir=" + profile, "--output=" + str(args.output),
                     "--seconds=" + str(0 if args.checks_only else args.seconds)],
                    cwd=ROOT, env=env, stdout=log, stderr=log)
                until, next_sample = time.monotonic() + 8*(args.seconds+5)+180, 0
                while child.poll() is None:
                    now = time.monotonic()
                    if now > until:
                        raise TimeoutError("Owned hair qualification exceeded its bounded deadline.")
                    if now >= next_sample:
                        reading = sampler.sample(root)
                        phase_path = args.output / "phase.json"
                        if phase_path.is_file():
                            phase = json.loads(phase_path.read_text(encoding="utf-8"))
                            if phase["measuring"]:
                                row = reading["heads"][0]
                                if row["partial"]:
                                    raise RuntimeError(f"Incomplete qualification telemetry: {row['errors']}")
                                readings.append({"phase": phase["id"], "at": reading["sampledAt"],
                                                 **{k: row[k] for k in (
                                                     "cpuPercent", "workingSetBytes", "privateBytes",
                                                     "readBytesPerSecond", "writeBytesPerSecond",
                                                     "threads", "handles", "processCount")}})
                        next_sample = now+2.1
                    time.sleep(.1)
                if child.returncode:
                    raise RuntimeError("Owned renderer qualification failed; inspect retained electron.log.")
        rendered = json.loads((args.output / "render.json").read_text(encoding="utf-8"))
        if args.checks_only:
            print(json.dumps({"report": str(args.output / "render.json"), "checks": rendered["checks"]}))
            return
        (args.output / "resource-readings.json").write_text(json.dumps(readings, indent=2), encoding="utf-8")
        summaries = []
        for movement in (False, True):
            for enabled in (False, True):
                phases = [p for p in rendered["phases"] if p["movement"] == movement and p["enabled"] == enabled]
                ids = {p["id"] for p in phases}
                samples = [r for r in readings if r["phase"] in ids]
                if len(samples) < 8 or any(r["cpuPercent"] is None for r in samples):
                    raise RuntimeError(f"Too few complete matched resource readings for movement={movement}, "
                                       f"enabled={enabled}: {len(samples)}; no performance claim.")
                summaries.append({"movement": movement, "enabled": enabled, "samples": len(samples),
                                  **{key: statistics.median(r[key] for r in samples)
                                     for key in samples[0] if key not in ("phase", "at")},
                                  "render": [p["timing"] for p in phases]})
        result = {"scope": "One separate warm Claire backend, owned Kokoro worker and sandboxed Electron renderer; no speech during measurement.",
                  "method": "ABBA off/on idle and deterministic head-motion phases; 3s warmup, same 480x600 canvas, original waves, FaceMesh.",
                  "limits": "Whole-machine normalized CPU. Summed resident pages may be shared. Private bytes are commit, not RAM. I/O includes pipes/devices. Draw timing is JS/GL submission, not GPU completion. No GPU/VRAM claim or human acceptance.",
                  "logicalProcessors": os.cpu_count(), "secondsPerPhase": args.seconds,
                  "summary": summaries, "readings": readings, "renderer": rendered}
        (args.output / "performance.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps({"report": str(args.output / "performance.json"), "summary": summaries}))
    finally:
        if child is not None:
            stop_desktop(child)
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=10)
            if thread.is_alive():
                raise RuntimeError("Owned hair qualification HTTP thread did not stop.")
        if state.speech_worker is not None:
            state.speech_worker.close()
        state.voice_owner.close()


if __name__ == "__main__":
    main()
