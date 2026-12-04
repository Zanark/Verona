const { spawn } = require("node:child_process");
const path = require("node:path");

function createSpeechDucking({ python, notify, launch = spawn }) {
  let guardian = null, queue = Promise.resolve(), closing = false;

  function start() {
    if (guardian) {
      if (guardian.released || guardian.stopping) throw new Error("Spotify guardian is ending; inspect before starting more speech.");
      return guardian.ready;
    }
    if (closing) throw new Error("The native speech player is closing.");
    if (!python || !path.isAbsolute(python)) throw new Error("Prepared Python is unavailable for Spotify ducking.");
    const env = Object.fromEntries(["SystemRoot", "WINDIR", "PATH", "PATHEXT", "LOCALAPPDATA",
      "TEMP", "TMP", "USERPROFILE"].filter(key => process.env[key]).map(key => [key, process.env[key]]));
    env.PYTHONNOUSERSITE = "1";
    env.PYTHONIOENCODING = "utf-8";
    const child = launch(python, ["-m", "verona.spotify_duck"], {
      cwd: path.join(__dirname, ".."), env, windowsHide: true, stdio: ["pipe", "pipe", "pipe"],
    });
    const state = { child, stopping: false, confirmed: false, released: false, stderr: "" };
    guardian = state;
    let readyResolve, readyReject, exitResolve, exitReject, pending = "";
    state.ready = new Promise((resolve, reject) => { readyResolve = resolve; readyReject = reject; });
    state.exited = new Promise((resolve, reject) => { exitResolve = resolve; exitReject = reject; });
    // Both lifecycle promises may reject before the caller reaches the corresponding await.
    state.exited.catch(() => {});
    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");
    const report = error => {
      readyReject(error);
      if (!state.stopping) notify(error);
      child.stdin.destroy();
    };
    child.stderr.on("data", chunk => {
      state.stderr = (state.stderr + chunk).slice(-4096);
      console.error(chunk.trimEnd());
    });
    child.stdout.on("data", chunk => {
      try {
        pending += chunk;
        if (pending.length > 4096) throw new Error("Oversized Spotify guardian response.");
        let newline;
        while ((newline = pending.indexOf("\n")) >= 0) {
          const value = JSON.parse(pending.slice(0, newline));
          pending = pending.slice(newline + 1);
          if (value.ready === true && !state.confirmed) {
            state.confirmed = true;
            clearTimeout(state.timer);
            readyResolve();
          } else if (value.released === true && !state.released) state.released = true;
          else throw new Error("Unexpected Spotify guardian response; inspect before retrying speech.");
        }
      } catch (error) { report(error); }
    });
    child.on("error", report);
    child.stdin.on("error", error => report(new Error(`Spotify control pipe failed: ${error.message}`)));
    child.on("close", (code, signal) => {
      clearTimeout(state.timer);
      if (guardian === state) guardian = null;
      const error = new Error(`Spotify ducking stopped${signal ? ` (${signal})` : ` (exit ${code})`}.`
        + (state.stderr ? ` ${state.stderr.trim()}` : " Inspect the Verona terminal before retrying."));
      if (code !== 0 || !state.confirmed || !state.released || !state.stopping) {
        readyReject(error); exitReject(error);
        if (!state.stopping) notify(error);
      } else exitResolve();
    });
    state.timer = setTimeout(() => {
      report(new Error("Spotify ducking confirmation timed out; speech was not started. Inspect before retrying."));
    }, 5000);
    return state.ready;
  }

  async function stop() {
    const state = guardian;
    if (!state) return;
    state.stopping = true;
    state.child.stdin.end("stop\n");
    let timer;
    try {
      await Promise.race([state.exited, new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error("Spotify restoration is unconfirmed; inspect the native terminal.")), 5000);
      })]);
    } finally { clearTimeout(timer); }
  }

  return {
    setActive(active) {
      if (typeof active !== "boolean") return Promise.reject(new Error("Invalid speech ducking command."));
      const run = () => active ? start() : stop();
      queue = queue.then(run, run);
      return queue;
    },
    close() {
      closing = true;
      if (guardian) {
        guardian.stopping = true;
        guardian.child.stdin.end();
      }
    },
  };
}

module.exports = { createSpeechDucking };
