const { app, BrowserWindow, ipcMain, screen, session, dialog } = require("electron");
const path = require("node:path");

const profile = process.argv.find((arg) => arg.startsWith("--user-data-dir="));
if (!profile) throw new Error("Launch through VeronaDesktop.cmd to use an owned disposable profile.");
app.setPath("userData", profile.slice("--user-data-dir=".length));
app.setPath("sessionData", profile.slice("--user-data-dir=".length));
app.commandLine.appendSwitch("disable-background-networking");
app.commandLine.appendSwitch("disable-component-update");
app.commandLine.appendSwitch("disable-sync");
app.commandLine.appendSwitch("host-resolver-rules", "MAP * ~NOTFOUND, EXCLUDE 127.0.0.1");

let window, timer, parentWatch, overlay = false, pinned = true, follow = true, controlBounds, overlayBounds;
let agentSocket;
let speechDucking;
let headZoom = 1, overlayAreaKey = "", overlayEnvelope, overlayViewport;
let interactionZoom = null;
let dormant = false;
const endpoint = process.env.VERONA_LOCAL_URL;
const agentEnabled = process.env.VERONA_AGENT_MODE === "1";
const agentPort = Number(process.env.VERONA_AGENT_PORT);
const headSlot = Number(process.env.VERONA_HEAD_SLOT || 0);
const python = process.env.VERONA_PYTHON;
delete process.env.VERONA_LOCAL_URL;
delete process.env.VERONA_AGENT_MODE;
delete process.env.VERONA_AGENT_PORT;
delete process.env.VERONA_HEAD_SLOT;
delete process.env.VERONA_PYTHON;
start({ url: endpoint }).catch(fatal);

function fatal(error) {
  const message = endpoint ? error.message.replaceAll(endpoint, "[private Verona URL]") : error.message;
  dialog.showErrorBox("Verona desktop failed", `${message}\nInspect the Verona terminal, then restart VeronaDesktop.cmd.`);
  console.error(message);
  app.exit(1);
}

function overlayLayout(area, previous, requestedZoom, slot = 0, envelope, oldViewport) {
  if (envelope) return croppedOverlayLayout(area, previous, requestedZoom, slot, envelope, oldViewport);
  const availableWidth = Math.max(1, area.width - 40), availableHeight = Math.max(1, area.height - 40);
  const baseScale = Math.min(1, availableWidth / 480, availableHeight / 600);
  const baseWidth = Math.max(1, Math.floor(480 * baseScale)), referenceHeight = Math.max(1, Math.floor(600 * baseScale));
  const maxZoom = Math.min(2.3, Math.floor(Math.min(availableWidth / baseWidth, availableHeight / referenceHeight) * 20) / 20);
  const zoom = Math.min(requestedZoom, maxZoom), growth = Math.max(1, zoom);
  const width = Math.round(baseWidth * growth), height = Math.round(referenceHeight * growth);
  const columns = Math.max(1, Math.floor((area.width - 20) / (width + 12)));
  const x = previous ? previous.x + (previous.width - width) / 2
    : area.x + area.width - width - 20 - (slot % columns) * (width + 12);
  const y = previous ? previous.y + (previous.height - height) / 2
    : area.y + 20 + Math.floor(slot / columns) * (height + 12);
  return { zoom, requestedZoom, maxZoom, referenceHeight, bounds: {
    x: Math.round(Math.max(area.x, Math.min(x, area.x + area.width - width))),
    y: Math.round(Math.max(area.y, Math.min(y, area.y + area.height - height))), width, height,
  } };
}

function croppedOverlayLayout(area, previous, requestedZoom, slot, envelope, oldViewport) {
  const aw = Math.max(1, area.width-40), ah = Math.max(1, area.height-40);
  const spanX = envelope.right-envelope.left, spanY = envelope.bottom-envelope.top;
  const baseScale = Math.min(1, Math.max(1, aw-16)/(spanX*273*.35), Math.max(1, ah-56)/(spanY*273*.35));
  const referenceHeight = 600*baseScale, unit = referenceHeight*.91/2;
  const maxZoom = Math.max(.35, Math.min(2.3, Math.floor(
    Math.min(Math.max(1, aw-16)/(spanX*unit), Math.max(1, ah-56)/(spanY*unit))*20)/20));
  const zoom = Math.min(requestedZoom, maxZoom), growth = Math.max(1, zoom);
  const width = Math.max(69, Math.ceil(spanX*unit*zoom+16));
  const height = Math.max(64, Math.ceil(spanY*unit*zoom+56));
  const viewport = {
    width: Math.max(480*baseScale*growth, 2*Math.max(Math.abs(envelope.left), Math.abs(envelope.right))*unit*zoom+16),
    height: Math.max(referenceHeight*growth, 2*Math.max(Math.abs(envelope.top), Math.abs(envelope.bottom))*unit*zoom+112),
  };
  viewport.left = viewport.width/2+(envelope.left+envelope.right)*unit*zoom/2-width/2;
  viewport.top = viewport.height/2+(envelope.top+envelope.bottom)*unit*zoom/2-(height+40)/2;
  const columns = Math.max(1, Math.floor((area.width-20)/(width+12)));
  const anchor = previous && oldViewport
    ? {x: previous.x+oldViewport.width/2-oldViewport.left, y: previous.y+oldViewport.height/2-oldViewport.top}
    : previous ? {x: previous.x+previous.width/2, y: previous.y+previous.height/2} : null;
  const x = anchor ? anchor.x-viewport.width/2+viewport.left
    : area.x+area.width-width-20-(slot % columns)*(width+12);
  const y = anchor ? anchor.y-viewport.height/2+viewport.top
    : area.y+20+Math.floor(slot/columns)*(height+12);
  return {zoom, requestedZoom, maxZoom, referenceHeight, viewport, bounds: {
    x: Math.round(Math.max(area.x, Math.min(x, area.x+area.width-width))),
    y: Math.round(Math.max(area.y, Math.min(y, area.y+area.height-height))), width, height,
  }};
}

async function start(config) {
  const url = new URL(config.url);
  if (url.protocol !== "http:" || url.hostname !== "127.0.0.1" || !url.port
      || url.pathname !== "/" || url.search || !/^#[A-Za-z0-9_-]{43}$/.test(url.hash)
      || url.username || url.password) throw new Error("Invalid private Verona endpoint.");
  await app.whenReady();
  if (process.platform === "win32") app.setAppUserModelId("Zanark.Verona");
  // An in-memory partition, never the owner's browser profile or a persisted Electron session.
  const isolated = session.fromPartition(`verona-${process.pid}`, { cache: false });
  isolated.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
  isolated.setPermissionCheckHandler(() => false);
  isolated.on("will-download", (event) => event.preventDefault());
  isolated.webRequest.onBeforeRequest((details, callback) => {
    const allowed = details.url.startsWith(url.origin + "/") || details.url.startsWith(`blob:${url.origin}/`);
    callback({ cancel: !allowed });
  });
  const area = screen.getPrimaryDisplay().workArea;
  window = new BrowserWindow({
    width: Math.min(1280, area.width - 40), height: Math.min(980, area.height - 40),
    frame: false, transparent: true, backgroundColor: "#00000000",
    resizable: false, maximizable: false, fullscreenable: false, show: false,
    title: "Verona",
    icon: path.join(__dirname, "..", "verona", "web", "verona.ico"),
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"), session: isolated,
      nodeIntegration: false, contextIsolation: true, sandbox: true,
      webSecurity: true, devTools: false, backgroundThrottling: false,
      spellcheck: false, navigateOnDragDrop: false,
      ...(agentEnabled ? { autoplayPolicy: "no-user-gesture-required",
        additionalArguments: ["--verona-agent"] } : {}),
    },
  });
  window.removeMenu();
  const pinAllDesktops = require("./all-desktops.cjs").createAllDesktops({python});
  function defaultAllDesktops(owned, parent) {
    if (process.platform !== "win32") return;
    owned.once("show", () => {
      pinAllDesktops(owned, {parent}).then(result => {
        owned.emit("verona:all-desktops", result);
      }).catch(error => {
        console.error(error.message);
        owned.emit("verona:all-desktops-failed", error);
        if (!window.isDestroyed() && !owned.isDestroyed()) {
          window.webContents.send("verona:window-warning", error.message);
        }
      });
    });
  }
  defaultAllDesktops(window);
  window.webContents.setZoomFactor(1);
  window.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  window.webContents.on("will-navigate", (event, destination) => {
    if (destination !== url.href) event.preventDefault();
  });
  window.webContents.on("will-redirect", (event) => event.preventDefault());
  window.webContents.on("render-process-gone", (_event, details) => fatal(new Error(`Face renderer stopped: ${details.reason}`)));
  window.webContents.on("unresponsive", () => {
    console.error("Verona desktop renderer is unresponsive; close and restart VeronaDesktop.cmd.");
  });
  let previous = "";
  function trusted(event) {
    if (event.sender !== window.webContents || event.senderFrame !== window.webContents.mainFrame
        || new URL(event.senderFrame.url).origin !== url.origin) throw new Error("Untrusted desktop command.");
  }
  speechDucking = require("./speech-ducking.cjs").createSpeechDucking({
    python,
    notify: error => {
      console.error(error.message);
      if (!window.isDestroyed()) window.webContents.send("verona:speech-ducking-error", error.message);
    },
  });
  ipcMain.handle("verona:speech-ducking", (event, active) => {
    trusted(event);
    return speechDucking.setActive(active);
  });
  const headMenu = require("./head-menu.cjs").installHeadMenu({
    BrowserWindow, ipcMain, screen, window, isolated, origin: url.origin, python, trusted,
    defaultAllDesktops,
  });
  function resizeOverlay(previous) {
    const area = screen.getDisplayMatching(previous || window.getBounds()).workArea;
    const slot = agentEnabled && Number.isInteger(headSlot) && headSlot >= 0 && headSlot < 8 ? headSlot : 0;
    const layout = overlayLayout(area, previous, headZoom, slot, overlayEnvelope, overlayViewport);
    overlayAreaKey = JSON.stringify(area);
    headZoom = layout.zoom;
    overlayViewport = layout.viewport;
    window.setBounds(layout.bounds);
    return {...layout, interactionZoom};
  }
  window.on("moved", () => {
    if (overlay && JSON.stringify(screen.getDisplayMatching(window.getBounds()).workArea) !== overlayAreaKey) {
      window.webContents.send("verona:mode", { overlay, ...resizeOverlay(window.getBounds()) });
    }
  });
  screen.on("display-metrics-changed", () => {
    if (overlay) window.webContents.send("verona:mode", { overlay, ...resizeOverlay(window.getBounds()) });
  });
  if (agentEnabled) {
    if (!Number.isInteger(agentPort) || agentPort < 1 || agentPort > 65535) {
      throw new Error("Invalid owned agent control endpoint.");
    }
    agentSocket = require("node:net").createConnection({ host: "127.0.0.1", port: agentPort });
    const report = (value) => agentSocket.write(JSON.stringify(value) + "\n");
    const captureHeadPreview = require("./head-preview.cjs").createHeadPreview(window.webContents,report);
    report({ token: url.hash.slice(1) });
    agentSocket.on("error", fatal);
    agentSocket.on("close", () => app.quit());
    ipcMain.handle("verona:agent-ready", (event) => {
      trusted(event);
      report({ event: "ready" });
    });
    ipcMain.handle("verona:agent-appearance", (event, value) => {
      trusted(event);
      if (!value || !value.colors || typeof value.colors !== "object"
          || (value.revision != null && !/^[0-9a-f]{32}$/.test(value.revision))) {
        throw new Error("Invalid native appearance confirmation.");
      }
      report({ event: "appearance", ...value });
    });
    ipcMain.handle("verona:agent-controls", (event, value) => {
      trusted(event);
      if (!value || !Array.isArray(value.controls) || value.controls.length > 64
          || (value.revision != null && !/^[0-9a-f]{32}$/.test(value.revision))) {
        throw new Error("Invalid native controls confirmation.");
      }
      report({event: "controls", ...value});
    });
    ipcMain.handle("verona:agent-result", (event, result) => {
      trusted(event);
      if (!result || !/^[0-9a-f]{32}$/.test(result.id)
          || !["playing", "completed", "failed", "cancelled"].includes(result.state)) {
        throw new Error("Invalid native speech result.");
      }
      report({ event: "job", ...result });
    });
    let pending = "";
    agentSocket.setEncoding("utf8");
    agentSocket.on("data", (chunk) => {
      try {
        pending += chunk;
        if (Buffer.byteLength(pending) > 8192) throw new Error("Oversized agent command.");
        let newline;
        while ((newline = pending.indexOf("\n")) >= 0) {
          const command = JSON.parse(pending.slice(0, newline));
          pending = pending.slice(newline + 1);
          if (command?.action === "close") { window.close(); continue; }
          if (command?.action === "preview" && /^[0-9a-f]{32}$/.test(command.id)) {
            captureHeadPreview(command.id);
            continue;
          }
          if (!command || !["say", "cancel", "configure"].includes(command.action)
              || (command.action === "configure"
                ? !/^[0-9a-f]{32}$/.test(command.revision)
                : !/^[0-9a-f]{32}$/.test(command.id))) throw new Error("Invalid agent command.");
          window.webContents.send("verona:agent", command);
        }
      } catch (error) { fatal(error); }
    });
    follow = false;
    pinned = true;
  }
  ipcMain.handle("verona:command", (event, action, value) => {
    trusted(event);
    if (action === "overlay" || action === "controls") {
      headMenu.dismiss();
      const next = action === "overlay";
      if (next !== overlay) {
        overlay = next;
        let layout;
        if (next) {
          controlBounds = window.getBounds();
          layout = resizeOverlay(overlayBounds);
        } else { overlayBounds = window.getBounds(); window.setBounds(controlBounds); }
        window.setAlwaysOnTop(overlay && pinned, "pop-up-menu");
        window.webContents.send("verona:mode", { overlay, zoom: headZoom, maxZoom: 2.3, ...layout });
      }
    } else if (action === "viewport") {
      if (!value || ![4,5].includes(Object.keys(value).length)
          || Object.keys(value).some(key=>!["left","right","top","bottom","interactionReserve"].includes(key))
          || ("interactionReserve" in value && value.interactionReserve !== true)
          || !["left", "right", "top", "bottom"].every(k => typeof value[k] === "number"
            && Number.isFinite(value[k]) && Math.abs(value[k]) <= 64)
          || value.left >= value.right || value.top >= value.bottom) {
        throw Error("Invalid native head envelope.");
      }
      if(value.interactionReserve) {
        if(interactionZoom===null)interactionZoom=headZoom;
      } else if(interactionZoom!==null) {
        headZoom=interactionZoom;interactionZoom=null;
      }
      overlayEnvelope = Object.fromEntries(["left","right","top","bottom"].map(key=>[key,value[key]]));
      if (overlay) window.webContents.send("verona:mode", {overlay, ...resizeOverlay(window.getBounds())});
    } else if (action === "zoom" && typeof value === "number" && Number.isFinite(value) && value >= .35 && value <= 2.3) {
      if(interactionZoom!==null)interactionZoom=value;
      headZoom = value;
      if (overlay) window.webContents.send("verona:mode", { overlay, ...resizeOverlay(window.getBounds()) });
    } else if (action === "pin" && typeof value === "boolean") {
      pinned = value;
      window.setAlwaysOnTop(overlay && pinned, "pop-up-menu");
    } else if (action === "follow" && typeof value === "boolean") {
      follow = value; previous = ""; syncCursorTimer();
    } else if (action === "sleep" && typeof value === "boolean") {
      dormant = value; previous = ""; syncCursorTimer();
    }
    else if (action === "minimize") window.minimize();
    else if (action === "close") window.close();
    else throw new Error("Unknown or invalid desktop command.");
    return { overlay, pinned, follow, dormant };
  });
  function pollCursor() {
    if (!follow || dormant || window.isDestroyed() || !window.isVisible() || window.isMinimized()) return;
    const point = screen.getCursorScreenPoint(), bounds = window.getContentBounds();
    const key = `${point.x},${point.y},${bounds.x},${bounds.y}`;
    if (key !== previous) {
      previous = key;
      window.webContents.send("verona:cursor", { x: point.x - bounds.x, y: point.y - bounds.y,
        screenX:point.x,screenY:point.y });
    }
  }
  function syncCursorTimer() {
    if (!follow || dormant) { clearInterval(timer); timer = null; }
    else if (!timer) timer = setInterval(pollCursor, 33);
  }
  syncCursorTimer();
  const parent = process.ppid;
  parentWatch = setInterval(() => {
    try { process.kill(parent, 0); }
    catch (error) {
      if (error.code !== "ESRCH") console.error(`Cannot verify owned Python host: ${error.code}`);
      app.quit();
    }
  }, 1000);
  await window.loadURL(url.href);
  if (agentEnabled) window.showInactive();
  else window.show();
}

app.on("window-all-closed", () => app.quit());
app.on("before-quit", () => {
  speechDucking?.close();
  clearInterval(timer); clearInterval(parentWatch); agentSocket?.destroy();
});
