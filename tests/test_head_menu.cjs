const {app, BrowserWindow, ipcMain, screen, session} = require("electron");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const http = require("node:http");
const path = require("node:path");
const {installHeadMenu, menuState, menuBounds} = require("../desktop/head-menu.cjs");
const argument = prefix => process.argv.find(arg => arg.startsWith(prefix)).slice(prefix.length);
const output = path.resolve(argument("--qualification-output="));
app.setPath("userData", path.resolve(argument("--user-data-dir=")));
app.setPath("sessionData", path.resolve(argument("--user-data-dir=")));
const report = {checks: [], scope: "Synthetic head controls only; no live head, speech, capture devices or desktop images."};
let server, head, popupOptions;
async function waitFor(probe) {
  for (let attempt = 0; attempt < 100; attempt++) {
    if (await probe()) return;
    await new Promise(resolve => setTimeout(resolve, 30));
  }
  throw Error("Owned fixture condition timed out.");
}
app.whenReady().then(async () => {
  await fs.mkdir(output, {recursive: true});
  const web = path.join(__dirname, "..", "verona", "web");
  const fixture = `<!doctype html><title>Verona | Synthetic fixture | Claire</title>
    <div id="overlay-toolbar"><button id="overlay-toggle">...</button><div id="overlay-options" hidden></div></div>
    <input id="zoom" type="range" min=".35" max="2.3" step=".05" value=".8">
    <input id="head-opacity" type="range" min="0" max="100" step="5" value="85">
    <script type="module">import {attachSessionControls} from "/session-controls.mjs";
    window.errors=[];const desktop=window.veronaDesktop;
    document.getElementById("zoom").oninput=()=>desktop.command("zoom",Number(document.getElementById("zoom").value));
    window.fixtureControls=attachSessionControls({...desktop,agentControls:async()=>{}},e=>window.errors.push(e.message));
    </script>`;
  const assets = new Set(["head-menu.html", "head-menu.css", "head-menu.mjs", "session-controls.mjs"]);
  server = http.createServer(async (req, res) => {
    if (req.url === "/") { res.setHeader("Content-Type", "text/html"); res.end(fixture); return; }
    const name = req.url.slice(1);
    if (!assets.has(name)) { res.writeHead(404); res.end(); return; }
    res.setHeader("Content-Type", name.endsWith(".mjs") ? "text/javascript" : name.endsWith(".css") ? "text/css" : "text/html");
    res.end(await fs.readFile(path.join(web, name)));
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const isolated = session.fromPartition("menu-synthetic-fixture");
  head = new BrowserWindow({show: false, width: 480, height: 600, webPreferences: {
    session: isolated, preload: path.join(__dirname, "..", "desktop", "preload.cjs"),
    sandbox: true, contextIsolation: true, nodeIntegration: false}});
  const trusted = event => {
    if (event.sender !== head.webContents || event.senderFrame !== head.webContents.mainFrame
        || new URL(event.senderFrame.url).origin !== origin) throw Error("Untrusted fixture.");
  };
  const calls = [];
  ipcMain.handle("verona:command", (event, id, value) => {
    trusted(event); calls.push({id, value});
    if (id === "zoom") head.setContentSize(500, 620);
    return {};
  });
  installHeadMenu({BrowserWindow: class {constructor(options) {popupOptions = options; return new BrowserWindow(options);}},
    ipcMain, screen, window: head, isolated, origin, python: null, trusted});
  await head.loadURL(origin);
  await waitFor(() => head.webContents.executeJavaScript("Boolean(window.fixtureControls)"));
  const headId = head.webContents.id;
  await head.webContents.executeJavaScript('document.getElementById("overlay-toggle").click()');
  await waitFor(() => BrowserWindow.getAllWindows().length === 2);
  const popup = BrowserWindow.getAllWindows().find(item => item !== head);
  await waitFor(() => popup.webContents.executeJavaScript('Boolean(document.getElementById("identity")?.textContent.includes("Synthetic"))'));
  const read = code => popup.webContents.executeJavaScript(code, true);
  assert.equal(popupOptions.transparent, false);
  assert.equal(popupOptions.parent, head);
  assert.equal(popupOptions.webPreferences.sandbox, true);
  assert.equal(popupOptions.webPreferences.nodeIntegration, false);
  assert.equal(popupOptions.webPreferences.contextIsolation, true);
  assert.equal(await read('document.querySelectorAll("canvas,audio,video").length'), 0);
  assert.equal(await read('document.getElementById("zoom-value").textContent'), "80%");
  assert.equal(await read('document.getElementById("opacity-value").textContent'), "85%");
  report.material = popupOptions.backgroundMaterial || "solid fallback";
  report.checks.push("One sandboxed controls-only popup; actual initial zoom/opacity and selected native material.");
  await read('document.getElementById("larger").click()');
  await waitFor(() => read('document.getElementById("zoom-value").textContent==="90%"'));
  assert.equal(popup.isDestroyed(), false, "Native head resize must not dismiss its active zoom control.");
  await read('const slider=document.getElementById("opacity");slider.value="60";slider.dispatchEvent(new Event("change"))');
  await waitFor(() => head.webContents.executeJavaScript('document.getElementById("head-opacity").value==="60"'));
  await waitFor(() => read('!document.getElementById("pin").disabled'));
  await read('document.getElementById("pin").click()');
  await waitFor(() => head.webContents.executeJavaScript('document.getElementById("pin-overlay").checked===false'));
  report.checks.push("Popup zoom, normal opacity and pin update the original renderer inputs without replacing the head.");
  await waitFor(() => read('!document.getElementById("manager").disabled'));
  await read('document.getElementById("manager").click()');
  await waitFor(() => read('!document.getElementById("error").hidden'));
  assert.match(await read('document.getElementById("error").textContent'), /Python path missing/);
  const denied = await read('window.veronaMenu.action("zoom",999).then(()=>false,()=>true)');
  assert.equal(denied, true);
  report.checks.push("Missing manager launcher is visibly actionable; invalid bounds reject instead of changing state.");
  const sizes = await read(`(()=>{const r=document.body.getBoundingClientRect();return {
    overflow:document.documentElement.scrollWidth>innerWidth,
    unnamed:[...document.querySelectorAll("button")].some(b=>!b.getAttribute("aria-label")),
    tiny:[...document.querySelectorAll("button")].some(b=>b.getBoundingClientRect().width<24)}})()`);
  assert.deepEqual(sizes, {overflow: false, unnamed: false, tiny: false});
  await read("new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))");
  await fs.writeFile(path.join(output, "controls.png"), (await popup.webContents.capturePage()).toPNG());
  await read('document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true}))');
  await waitFor(() => BrowserWindow.getAllWindows().length === 1);
  assert.equal(head.webContents.id, headId);
  assert.equal(await head.webContents.executeJavaScript("window.errors.length"), 0);
  assert.deepEqual(calls, [{id: "zoom", value: .9}, {id: "pin", value: false}]);
  report.checks.push("Accessible bounded layout, retained controls-only compositor capture, Escape destroys popup but preserves head.");
  assert.throws(() => menuState({title:"bad",controls:[{id:"arbitrary",disabled:false}]}));
  const bounds = menuBounds({x:-500,y:50,width:300,height:180},
    {x:500,y:-500}, {x:0,y:0,width:30,height:24});
  assert(bounds.x>=-500 && bounds.x+bounds.width<=-200 && bounds.y>=50 && bounds.y+bounds.height<=230);
  head.destroy();
  await new Promise(resolve => server.close(resolve)); server = null;
  await fs.writeFile(path.join(output, "menu-report.json"), JSON.stringify(report,null,2));
  console.log(JSON.stringify(report)); app.quit();
}).catch(async error => {
  report.error = error.stack;
  await fs.mkdir(output,{recursive:true});
  await fs.writeFile(path.join(output,"menu-report.json"),JSON.stringify(report,null,2));
  for (const window of BrowserWindow.getAllWindows()) window.destroy();
  server?.close();
  console.error(error.stack); app.exit(1);
});
