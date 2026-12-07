const {execFile} = require("node:child_process");
const path = require("node:path");

function nativeHandle(window) {
  if (window.isDestroyed()) throw Error("The owned window has closed.");
  const value = window.getNativeWindowHandle();
  if (value.length === 8) return value.readBigUInt64LE().toString();
  if (value.length === 4) return String(value.readUInt32LE());
  throw Error("Unsupported Windows native handle size.");
}

function createAllDesktops({python, launch = execFile}) {
  return function pin(window, {parent, inspect = false} = {}) {
    if (!python || !path.isAbsolute(python)) {
      return Promise.reject(Error("Prepared Python is unavailable for Windows all-desktops pinning."));
    }
    const hwnd = nativeHandle(window);
    const args = ["-m", "verona.all_desktops", "--hwnd", hwnd, "--pid", String(process.pid)];
    if (parent) args.push("--parent", nativeHandle(parent));
    if (inspect) args.push("--inspect");
    const env = Object.fromEntries(["SystemRoot", "WINDIR", "PATH", "PATHEXT", "LOCALAPPDATA",
      "TEMP", "TMP", "USERPROFILE"].filter(key => process.env[key]).map(key => [key, process.env[key]]));
    env.PYTHONNOUSERSITE = "1";
    env.PYTHONIOENCODING = "utf-8";
    return new Promise((resolve, reject) => {
      launch(python, args, {cwd: path.join(__dirname, ".."), env, windowsHide: true,
        timeout: 12000, maxBuffer: 8192}, (error, stdout, stderr) => {
        if (error) {
          reject(Error(`All-desktops pinning is unconfirmed. Inspect before retrying. ${stderr?.trim() || error.message}`));
          return;
        }
        try {
          const result = JSON.parse(stdout);
          if (result.hwnd !== hwnd || result.pid !== process.pid || typeof result.pinned !== "boolean"
              || (!inspect && !parent && !result.pinned)) throw Error("Invalid owned pin confirmation.");
          resolve(result);
        } catch (error) { reject(error); }
      });
    });
  };
}

module.exports = {createAllDesktops};
