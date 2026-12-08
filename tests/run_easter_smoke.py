"""Qualify secret interactions in one owned native window, without speech or GIFs."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import threading
from types import SimpleNamespace
from unittest.mock import patch

from verona.desktop import ELECTRON, ROOT, stop_desktop
from verona.server import LocalServer, State, WEB


PROBE = """
window.eggQualification={
  get ready(){return Boolean(renderer&&blinking&&idleLife);},
  get renderer(){return renderer;},get eggs(){return easterEggs;},
  get state(){return {loaded:Boolean(interactions),kind:easterEggs?.kind,moving:easterEggs?.moving,raf,
    policy:easterEggs?{...easterEggs.settings}:null,sleeping:performanceSleeping,physical:physicalPerformance,
    flow:Boolean(renderer.rainbowFlow),features:renderer.cursorFeatures,
    zoom:Number($("zoom").value),effectiveZoom:overlayHeadZoom};},
  freeze(){blinking?.setActive(false);idleLife?.setActive(false);cancelAnimationFrame(raf);raf=0;},
  init(){
    this.freeze();document.documentElement.classList.add("managed-head");
    $("follow-eyes").checked=true;$("hair-physics").checked=false;
    cursor={x:innerWidth/2,y:innerHeight/2};renderer.gaze=[0,0];renderer.headAngles=[0,0];
    this.cancel();draw();this.freeze();
  },
  cancel(){resetInteractions();if(easterEggs)easterEggs.cooldown=0;draw();this.freeze();},
  start(kind){this.cancel();easterEggs.trigger(kind,performance.now());refreshIdleLife();draw();},
  frame(kind,seconds){
    this.freeze();resetInteractions();easterEggs.cooldown=0;
    const now=performance.now();easterEggs.trigger(kind,now-seconds*1000);easterEggs.lastFrame=now;
    const pose=easterEggs.sample(now,true);
    renderer.draw(0,0,pose||restingIdle);this.freeze();
  },
  draw,async policy(){return (await (await request("/api/session")).json()).easterEggSettings;},
  performance(value){physicalPerformance=value;performanceSleeping=false;draw();this.freeze();},
  lock(value){agentLocked=value;refreshIdleLife();draw();this.freeze();}
};
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--model", choices=("claire", "akari"), default="claire")
    parser.add_argument("--mode", choices=("enabled", "disabled", "performance", "headpat", "corrupt"), default="enabled")
    args = parser.parse_args()
    output, fixture = args.output.resolve(), args.fixture.resolve()
    if output.exists():
        parser.error("Choose a new receipt directory; failed evidence must remain.")
    output.mkdir(parents=True)
    metadata = json.loads((fixture / "mesh.json").read_text(encoding="utf-8"))
    binary = (fixture / "mesh.bin").read_bytes()
    engine = SimpleNamespace(mesh_metadata=metadata, mesh_bytes=binary)
    if args.model == "akari":
        import numpy as np
        from verona.anime import prepare_anime

        def no_generation(*_args, **_kwargs):
            raise RuntimeError("This geometry fixture cannot generate speech.")

        engine.identity = metadata["identity"]
        engine.center, engine.scale = np.array(metadata["center"]), metadata["scale"]
        engine.neutral = (np.frombuffer(binary, dtype="<i2", count=metadata["vertices"] * 3)
                          .reshape(-1, 3) / metadata["quantization"] * engine.scale + engine.center)
        engine.edges = np.frombuffer(binary, dtype="<u4", offset=metadata["edgeOffset"],
                                     count=metadata["edges"] * 2).reshape(-1, 2)
        engine.triangles = np.frombuffer(binary, dtype="<u4", offset=metadata["triangleOffset"],
                                         count=metadata["triangles"] * 3).reshape(-1, 3)
        engine.generate = no_generation
        prepare_anime(engine)
    data = output / "local-data"
    data.mkdir()
    with patch.dict(os.environ, {"LOCALAPPDATA": str(data)}):
        from verona.easter_settings import DEFAULTS, save_settings, settings_path
        if args.mode != "disabled":
            save_settings({**DEFAULTS, "enabled": True, "rainbow": args.mode != "headpat"})
        if args.mode == "corrupt":
            settings_path().write_text("broken", encoding="utf-8")
        state = State(engine, [{"name": "Kokoro Heart", "culture": "en-US"}])
        state.appearance = {"model": args.model, "session": "Qualification", "colors": {},
                            "performanceMode": args.mode == "performance"}
        source = output / "interaction-app.js"
        source.write_text((WEB / "app.js").read_text(encoding="utf-8") + PROBE, encoding="utf-8")
        state.static["/app.js"] = (str(source), "text/javascript; charset=utf-8")
        server = LocalServer(0, state)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05})
        thread.start()
        child = None
        try:
            environment = {k: os.environ[k] for k in (
                "SystemRoot", "WINDIR", "TEMP", "TMP", "USERPROFILE", "APPDATA",
                "LOCALAPPDATA", "PATH") if k in os.environ}
            environment["VERONA_LOCAL_URL"] = server.url
            with (output / "native.log").open("w", encoding="utf-8") as log:
                child = subprocess.Popen(
                    [str(ELECTRON), str(ROOT / "tests" / "easter_smoke.cjs"),
                     "--user-data-dir=" + str(output / "profile"), "--output=" + str(output),
                     "--mode=" + args.mode],
                    cwd=ROOT, env=environment, stdout=log, stderr=log)
                child.wait(timeout=150)
            if child.returncode:
                raise RuntimeError("Native interaction qualification failed; inspect retained native.log/report.json.")
            report = json.loads((output / "report.json").read_text(encoding="utf-8"))
            if report.get("error") or len(report.get("checks", [])) < (8 if args.mode == "enabled" else 2):
                raise RuntimeError("Incomplete native interaction qualification receipt.")
            print(json.dumps({"model": args.model, "checks": report["checks"],
                              "report": str(output / "report.json")}))
        finally:
            if child is not None:
                stop_desktop(child)
            state.stop.set()
            server.shutdown()
            server.server_close()
            thread.join(timeout=10)
            if thread.is_alive():
                raise RuntimeError("Owned interaction fixture HTTP thread did not stop.")


if __name__ == "__main__":
    main()
