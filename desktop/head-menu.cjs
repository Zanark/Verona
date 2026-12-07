const path = require("node:path");
const {execFile} = require("node:child_process");

const CONTROL_IDS = new Set(["zoom", "head-opacity", "pin-overlay"]);

function menuState(value) {
  if (!value || typeof value.title !== "string" || value.title.length > 200
      || !Array.isArray(value.controls) || value.controls.length > 3
      || (value.diagnostic !== undefined && (typeof value.diagnostic !== "string"
        || value.diagnostic.length > 1000))) throw Error("Invalid head menu state.");
  const seen = new Set();
  for (const control of value.controls) {
    if (!control || !CONTROL_IDS.has(control.id) || seen.has(control.id)
        || typeof control.disabled !== "boolean") throw Error("Invalid head menu control.");
    seen.add(control.id);
    if (control.id === "pin-overlay") {
      if (typeof control.value !== "boolean") throw Error("Invalid head pin state.");
    } else if (![control.value, control.min, control.max, control.step].every(Number.isFinite)
        || control.min >= control.max || control.step <= 0
        || control.value < control.min || control.value > control.max
        || (control.id === "zoom" ? control.min < .35 || control.max > 2.3
          : control.min < 0 || control.max > 100)) throw Error("Invalid head menu range.");
  }
  return value;
}

function menuBounds(area, head, anchor, preferredHeight = 304) {
  const width = Math.min(380, area.width), height = Math.min(preferredHeight, area.height);
  return {width, height,
    x: Math.round(Math.max(area.x, Math.min(head.x + anchor.x + anchor.width / 2 - width / 2,
      area.x + area.width - width))),
    y: Math.round(Math.max(area.y, Math.min(head.y + anchor.y + anchor.height + 6,
      area.y + area.height - height)))};
}

function installHeadMenu({BrowserWindow, ipcMain, screen, window, isolated, origin, python, trusted, defaultAllDesktops}) {
  const menuURL = `${origin}/head-menu.html`;
  let popup = null, state, pending = null, serial = 0, opening = null, openingManager = false, anchor;
  let preferredHeight = 304, dragging = null;
  function bounds() {
    return menuBounds(screen.getDisplayMatching(window.getBounds()).workArea,
      window.getContentBounds(), anchor, preferredHeight);
  }
  function fromPopup(event) {
    if (!popup || event.sender !== popup.webContents || event.senderFrame !== popup.webContents.mainFrame
        || event.senderFrame.url !== menuURL) throw Error("Untrusted head menu command.");
  }
  function dismiss() {
    dragging = null;
    if (pending) {
      clearTimeout(pending.timer);
      pending.reject(Error("Head menu closed; action outcome is not confirmed. Inspect current settings; do not retry automatically."));
      pending = null;
    }
    if (popup) {
      const owned = popup; popup = null; owned.destroy();
      if (!window.isDestroyed()) window.webContents.send("verona:menu-action", {id: "visibility", open: false});
    }
  }
  function publish(value) {
    state = menuState(value);
    if (popup && !popup.isDestroyed()) popup.webContents.send("verona:menu-state", state);
  }
  ipcMain.handle("verona:menu-open", async (event, value, position) => {
    trusted(event);
    if (popup || opening) { dismiss(); return; }
    publish(value);
    if (!position || !["x", "y", "width", "height"].every(key => Number.isFinite(position[key]))
        || position.width < 0 || position.height < 0) throw Error("Invalid head menu anchor.");
    anchor = position;
    preferredHeight = 304;
    const owned = new BrowserWindow({...bounds(), parent: window, frame: false,
      transparent: true, backgroundColor: "#00000000",
      resizable: false, minimizable: false, maximizable: false, fullscreenable: false,
      skipTaskbar: true, show: false, title: "Verona head controls",
      webPreferences: {preload: path.join(__dirname, "menu-preload.cjs"), session: isolated,
        nodeIntegration: false, contextIsolation: true, sandbox: true,
        webSecurity: true, devTools: false, spellcheck: false, navigateOnDragDrop: false,
        enablePreferredSizeMode: true}});
    popup = owned;
    defaultAllDesktops?.(owned, window);
    owned.removeMenu();
    owned.webContents.setWindowOpenHandler(() => ({action: "deny"}));
    owned.webContents.on("will-navigate", event => event.preventDefault());
    owned.webContents.on("will-redirect", event => event.preventDefault());
    owned.webContents.on("preferred-size-changed", (_event, size) => {
      if (popup !== owned || !Number.isFinite(size.height)) return;
      preferredHeight = Math.max(160, Math.min(640, Math.ceil(size.height)));
      owned.setBounds(bounds());
    });
    owned.webContents.on("render-process-gone", () => {
      window.webContents.send("verona:menu-action", {id: "error", error: "Head controls renderer stopped. The speaking head was not restarted."});
      dismiss();
    });
    owned.on("blur", dismiss);
    owned.on("closed", () => { if (popup === owned) popup = null; });
    opening = owned.loadURL(menuURL);
    try {
      await opening;
      if (popup === owned) {
        owned.show();
        window.webContents.send("verona:menu-action", {id: "visibility", open: true});
      }
    }
    catch (error) {
      if (popup !== owned && owned.isDestroyed()) return;
      dismiss();
      console.error(`Head controls could not open: ${error.message}`);
      throw Error(`Head controls could not open: ${error.message}`);
    }
    finally { opening = null; }
  });
  ipcMain.handle("verona:menu-publish", (event, value) => { trusted(event); publish(value); });
  ipcMain.handle("verona:menu-read", event => { fromPopup(event); return state; });
  ipcMain.handle("verona:menu-dismiss", event => { fromPopup(event); dismiss(); });
  ipcMain.handle("verona:menu-drag", (event, phase, x, y) => {
    fromPopup(event);
    if (phase === "end") { dragging = null; return; }
    if (!["begin", "move"].includes(phase) || ![x, y].every(
      coordinate => Number.isFinite(coordinate) && Math.abs(coordinate) <= 65536)) {
      throw Error("Invalid head drag coordinates.");
    }
    if (phase === "begin") {
      if (dragging) throw Error("A head drag is already active.");
      dragging = {x, y, bounds: window.getBounds()};
      return;
    }
    if (!dragging) throw Error("Start a head drag before moving it.");
    const target = {...dragging.bounds, x: Math.round(dragging.bounds.x + x - dragging.x),
      y: Math.round(dragging.bounds.y + y - dragging.y)};
    const area = screen.getDisplayMatching(target).workArea;
    window.setPosition(
      Math.max(area.x, Math.min(target.x, area.x + Math.max(0, area.width - target.width))),
      Math.max(area.y, Math.min(target.y, area.y + Math.max(0, area.height - target.height))));
  });
  ipcMain.handle("verona:menu-result", (event, result) => {
    trusted(event);
    if (!pending || result?.requestId !== pending.id) return;
    const current = pending; pending = null; clearTimeout(current.timer);
    if (typeof result.error === "string") current.reject(Error(result.error.slice(0, 300)));
    else {
      try { publish(result.state); current.resolve(state); }
      catch (error) { current.reject(error); throw error; }
    }
  });
  ipcMain.handle("verona:menu-action", async (event, id, value) => {
    fromPopup(event);
    if (pending || openingManager) throw Error("Wait for the current control change.");
    if (id === "manager") {
      if (!python || !path.isAbsolute(python)) throw Error("Prepared Python path missing; launch this head with the updated desktop host.");
      openingManager = true;
      try { await new Promise((resolve, reject) => execFile(python, ["-m", "verona.agent", "open-manager"],
        {cwd: path.join(__dirname, ".."), windowsHide: true, timeout: 8000, maxBuffer: 4096},
        (error, stdout, stderr) => {
          if (error) {
            if (error.killed || error.code === "ETIMEDOUT") {
              reject(Error("Manager opening timed out and is not confirmed. Inspect your browser and VeronaAgent.cmd doctor; do not retry automatically."));
              return;
            }
            let message = "Manager could not open; inspect VeronaAgent.cmd doctor. Nothing was restarted.";
            try { message = JSON.parse(stderr.trim()).error || message; }
            catch { /* A failed child may have no structured diagnostic. */ }
            reject(Error(message));
          } else {
            try {
              if (JSON.parse(stdout.trim()).opened !== true) throw Error("Missing browser confirmation.");
              resolve();
            } catch {
              reject(Error("Manager opening was not confirmed. Inspect your browser and VeronaAgent.cmd doctor; do not retry automatically."));
            }
          }
        })); }
      finally { openingManager = false; }
      return state;
    }
    if (id === "close") { dismiss(); window.close(); return; }
    const control = state.controls.find(item => item.id === id);
    if (!control || control.disabled || (id === "pin-overlay" ? typeof value !== "boolean"
      : !Number.isFinite(value) || value < control.min || value > control.max)) throw Error("Choose an available head control value.");
    const requestId = ++serial;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        pending = null;
        reject(Error("Head control confirmation timed out. Inspect current settings; no change was replayed."));
      }, 5000);
      pending = {id: requestId, timer, resolve, reject};
      window.webContents.send("verona:menu-action", {requestId, id, value});
    });
  });
  for (const event of ["move", "resize"]) window.on(event, () => {
    if (popup) popup.setBounds(bounds());
  });
  for (const event of ["hide", "minimize", "closed"]) window.on(event, dismiss);
  return {dismiss};
}

module.exports = {installHeadMenu, menuState, menuBounds};
