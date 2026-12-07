"""Exercise owned real desktop windows and synthetic background, never user apps."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

from verona.desktop import ELECTRON, ROOT, stop_desktop
from verona.mesh import claire_topology
from verona.server import LocalServer, create_state


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--zoom-only", action="store_true", help="Qualify zoom and same-owner playback without desktop capture.")
    parser.add_argument("--ear-hair", action="store_true", help="Add matched full/cropped lateral-head pixel witnesses to --zoom-only.")
    parser.add_argument("--viewport-fixture", type=Path, help="Use an existing public-safe mesh/expression fixture; no TTS or inference.")
    args = parser.parse_args()
    if args.ear_hair and not args.zoom_only:
        parser.error("--ear-hair requires --zoom-only; it does not qualify desktop composition.")
    if args.output.exists() or not ELECTRON.is_file():
        parser.error("Choose a NEW receipt directory and explicitly set up the desktop runtime first.")
    args.output.mkdir(parents=True)
    with (patch("verona.engine.claire_topology", side_effect=lambda neutral, scene, cache, fingerprint:
                claire_topology(neutral, scene, args.output / "derived-cache", fingerprint)),
          patch("verona.speech.ROOT", args.output.resolve())):
        run(args)


def run(args) -> None:
    if args.viewport_fixture:
        from verona.server import State, WEB
        fixture = args.viewport_fixture.resolve()
        mesh_metadata = json.loads((fixture / "mesh.json").read_text())
        state = State(SimpleNamespace(mesh_metadata=mesh_metadata,
                                      mesh_bytes=(fixture / "mesh.bin").read_bytes()),
                      [{"name": "Kokoro Heart", "culture": "en-US"}])
        state.appearance = {"model": "akari" if "anime" in mesh_metadata else "claire",
                            "session": "Fixture", "colors": {}}
        source = (WEB / "app.js").read_text(encoding="utf-8")
        probe = args.output.resolve() / "viewport-app.js"
        probe.write_text(source + """
window.nativeQualification = {get renderer() { return renderer; },
  freeze() { audio.pause(); blinking?.setActive(false); idleLife?.setActive(false);
    cancelAnimationFrame(raf); raf=0; }, draw};
""", encoding="utf-8")
        state.static["/app.js"] = (str(probe), "text/javascript; charset=utf-8")
        if (fixture / "expressions.json").is_file():
            expressions = fixture / "expressions.json"
            for expression in json.loads(expressions.read_text()):
                state.static[f"/fixture-{expression}"] = (str(fixture / f"{expression}.bin"), "application/octet-stream")
        else:
            metadata = json.loads((fixture / "motion.json").read_text())
            expressions = args.output.resolve() / "fixture-expressions.json"
            expressions.write_text(json.dumps({metadata["expression"]: metadata}), encoding="utf-8")
            state.static[f"/fixture-{metadata['expression']}"] = (str(fixture / "motion.bin"), "application/octet-stream")
        state.static["/fixture-expressions"] = (str(expressions), "application/json")
    else:
        state = create_state()
    server = LocalServer(0, state)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05})
    thread.start()
    environment = {key: os.environ[key] for key in
                   ("SystemRoot", "WINDIR", "TEMP", "TMP", "USERPROFILE", "APPDATA",
                    "LOCALAPPDATA", "PATH") if key in os.environ}
    try:
        environment["VERONA_LOCAL_URL"] = server.url
        environment["VERONA_PYTHON"] = sys.executable
        with tempfile.TemporaryDirectory(prefix="owned-desktop-", dir=args.output) as directory:
            with (args.output / "desktop-stderr.log").open("w") as log:
                child = subprocess.Popen(
                    [str(ELECTRON), str(ROOT / "tests" / "desktop_smoke.cjs"),
                     f"--user-data-dir={Path(directory).resolve()}",
                     f"--qualification-output={args.output.resolve()}",
                     *(["--zoom-only"] if args.zoom_only else []),
                     *(["--ear-hair"] if args.ear_hair else []),
                     *(["--viewport-only"] if args.viewport_fixture else [])],
                    text=True, cwd=ROOT, env=environment,
                    stdout=log, stderr=log,
                )
                try:
                    until = time.monotonic() + 120
                    while not (args.output / "desktop-report.json").exists() and child.poll() is None:
                        if time.monotonic() >= until:
                            raise TimeoutError("Native desktop did not produce its receipt in 120 seconds.")
                        time.sleep(.05)
                    stop_desktop(child)
                    result = child.returncode
                finally:
                    stop_desktop(child)
                if result:
                    raise RuntimeError(f"Native desktop qualification failed ({result}); keep its receipt.")
                report = json.loads((args.output / "desktop-report.json").read_text())
                if report.get("error") or len(report.get("checks", [])) < 10:
                    raise RuntimeError("Native qualification did not produce its full expected receipt.")
    finally:
        state.stop.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)
        if thread.is_alive():
            raise RuntimeError("Owned desktop qualification server did not stop.")
    print(json.dumps({"serverStopped": True, "desktopStopped": True, "profileRemoved": True,
                      "report": str(args.output / "desktop-report.json")}))


if __name__ == "__main__":
    main()
