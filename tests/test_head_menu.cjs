const {app, BrowserWindow, ipcMain, screen, session} = require("electron");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const http = require("node:http");
const path = require("node:path");
const vm = require("node:vm");
const sourcePath = path.join(__dirname, "..", "desktop", "head-menu.cjs");
let managerMode = "failure", managerCalls = [];
const moduleFixture = {exports: {}};
vm.runInNewContext(require("node:fs").readFileSync(sourcePath, "utf8"), {
  module: moduleFixture, __dirname: path.dirname(sourcePath), setTimeout, clearTimeout,
  require: name => name === "node:child_process" ? {execFile(python, args, options, done) {
    managerCalls.push({python, args, options});
    setTimeout(() => {
      if (managerMode === "failure") done(Error("Fixture failure"), "", '{"error":"Fixture manager is unavailable; nothing restarted."}');
      else if (managerMode === "timeout") done(Object.assign(Error("Fixture timeout"), {killed:true}), "", "");
      else done(null, managerMode === "success" ? '{"opened":true}' : '{"unexpected":true}', "");
    }, 120);
  }} : require(name),
});
const {installHeadMenu, menuState, menuBounds} = moduleFixture.exports;
const argument = prefix => process.argv.find(arg => arg.startsWith(prefix)).slice(prefix.length);
const output = path.resolve(argument("--qualification-output="));
const missingPython = process.argv.includes("--missing-python");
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
    <style>body{background:repeating-linear-gradient(45deg,#d9e7ff 0 40px,#34486b 40px 80px)}</style>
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
  let fixtureArea = screen.getPrimaryDisplay().workArea;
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
    ipcMain, screen: {getDisplayMatching: () => ({workArea: fixtureArea})},
    window: head, isolated, origin, python: missingPython ? null : process.execPath, trusted});
  await head.loadURL(origin);
  await waitFor(() => head.webContents.executeJavaScript("Boolean(window.fixtureControls)"));
  const headId = head.webContents.id;
  await head.webContents.executeJavaScript('document.getElementById("overlay-toggle").click()');
  await waitFor(() => BrowserWindow.getAllWindows().length === 2);
  let popup = BrowserWindow.getAllWindows().find(item => item !== head);
  await waitFor(() => popup.webContents.executeJavaScript('Boolean(document.getElementById("identity")?.textContent.includes("Synthetic"))'));
  const read = code => popup.webContents.executeJavaScript(code, true);
  assert.equal(popupOptions.transparent, true);
  assert.equal(popupOptions.backgroundMaterial, undefined);
  assert.equal(popupOptions.parent, head);
  assert.equal(popupOptions.webPreferences.sandbox, true);
  assert.equal(popupOptions.webPreferences.nodeIntegration, false);
  assert.equal(popupOptions.webPreferences.contextIsolation, true);
  assert.equal(await read('document.querySelectorAll("canvas,audio,video").length'), 0);
  assert.equal(await read('document.getElementById("zoom-value").textContent'), "80%");
  assert.equal(await read('document.getElementById("opacity-value").textContent'), "85%");
  report.material = "Authored alpha-composited CSS glass; no native acrylic or desktop sampling.";
  report.checks.push("One transparent sandboxed controls-only popup; actual initial zoom/opacity, no native material.");
  assert.equal(await read('document.getElementById("head-name").textContent'), "Synthetic fixture");
  assert.equal(await read('document.getElementById("model-name").textContent'), "Claire");
  assert.match(await read('document.getElementById("manager").innerText'), /Verona Manager/);
  assert.equal(await read('document.body.innerText.includes("Acrylic")'), false);
  assert.match(await read('document.getElementById("fit").getAttribute("aria-label")'), /100%/);
  if (missingPython) {
    await read('document.getElementById("manager").click()');
    await waitFor(() => read('!document.getElementById("error").hidden'));
    assert.match(await read('document.getElementById("error").textContent'), /Prepared Python path missing/);
    assert.equal(managerCalls.length, 0);
    head.destroy();
    await new Promise(resolve => server.close(resolve)); server = null;
    report.checks.push("Missing prepared Python visibly rejects without spawning, fallback or manager creation.");
    await fs.writeFile(path.join(output, "menu-report.json"), JSON.stringify(report,null,2));
    app.quit(); return;
  }
  await read('document.getElementById("larger").click()');
  await waitFor(() => read('document.getElementById("zoom-value").textContent==="90%"'));
  assert.equal(popup.isDestroyed(), false, "Native head resize must not dismiss its active zoom control.");
  await read('document.getElementById("smaller").click()');
  await waitFor(() => read('document.getElementById("zoom-value").textContent==="80%"'));
  await read('document.getElementById("fit").click()');
  await waitFor(() => read('document.getElementById("zoom-value").textContent==="100%"'));
  await read('const slider=document.getElementById("opacity");slider.value="60";slider.dispatchEvent(new Event("change"))');
  await waitFor(() => head.webContents.executeJavaScript('document.getElementById("head-opacity").value==="60"'));
  await waitFor(() => read('!document.getElementById("pin").disabled'));
  await read('document.getElementById("pin").click()');
  await waitFor(() => head.webContents.executeJavaScript('document.getElementById("pin-overlay").checked===false'));
  report.checks.push("Popup zoom, normal opacity and pin update the original renderer inputs without replacing the head.");
  await waitFor(() => read('!document.getElementById("manager").disabled'));
  const alignment = await read(`(()=>{const a=document.querySelector("#smaller svg").getBoundingClientRect(),
    b=document.querySelector("#larger svg").getBoundingClientRect();return Math.abs(a.y+a.height/2-b.y-b.height/2)})()`);
  assert.equal(alignment, 0);
  const capture = async name => {
    await read("new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))");
    const image = await popup.webContents.capturePage();
    await fs.writeFile(path.join(output, name), image.toPNG());
    return image;
  };
  const image = await capture("controls.png");
  const pixels = image.toBitmap();
  const alpha = {clear: 0, translucent: 0};
  for (let i=3;i<pixels.length;i+=4) {
    if (pixels[i]===0) alpha.clear++;
    else if (pixels[i]<255) alpha.translucent++;
  }
  assert(alpha.clear>0 && alpha.translucent>1000);
  report.alpha = alpha;
  await read('document.documentElement.style.backgroundColor="white"');
  const whiteImage = await capture("white-background.png");
  const whitePixels = whiteImage.toBitmap(), imageSize = whiteImage.getSize();
  const samples = await read(`[".brand","#zoom-value","#model-name"].map(selector=>{
    const node=document.querySelector(selector),r=node.getBoundingClientRect();
    return {selector,x:selector==="#zoom-value"?r.left+6:r.right-4,y:r.top+r.height/2,
      color:getComputedStyle(node).color.match(/[\\d.]+/g).slice(0,3).map(Number),
      scale:innerWidth};
  })`);
  const luminance = rgb => rgb.map(value => {
    const channel = value/255;
    return channel <= .04045 ? channel/12.92 : ((channel+.055)/1.055)**2.4;
  }).reduce((sum,value,index) => sum + value*[.2126,.7152,.0722][index],0);
  report.whiteBackdropTextContrast = {};
  for (const sample of samples) {
    const scale = imageSize.width/sample.scale;
    const offset = (Math.floor(sample.y*scale)*imageSize.width+Math.floor(sample.x*scale))*4;
    const background = [whitePixels[offset+2],whitePixels[offset+1],whitePixels[offset]];
    const ratio = (luminance(sample.color)+.05)/(luminance(background)+.05);
    assert(ratio>=4.5, `${sample.selector} contrast ${ratio} over white`);
    report.whiteBackdropTextContrast[sample.selector] = ratio;
  }
  await read('document.documentElement.style.backgroundColor=""');
  for (const mode of ["failure", "uncertain", "timeout", "success"]) {
    managerMode = mode;
    await read('document.getElementById("manager").click()');
    assert.equal(await read('document.getElementById("status").textContent'), "Opening Manager in your browser...");
    assert.equal(await read('document.getElementById("manager").disabled'), true);
    await waitFor(() => read('!document.getElementById("manager").disabled'));
    if (mode === "success") {
      assert.equal(await read('document.getElementById("error").hidden'), true);
      assert.equal(await read('document.getElementById("status").textContent'), "Manager sent to your browser.");
    } else {
      assert.equal(await read('document.getElementById("error").hidden'), false);
      assert.match(await read('document.getElementById("error").textContent'),
        mode === "failure" ? /nothing restarted/ : /not confirmed.*do not retry automatically/);
      await waitFor(() => read('document.getElementById("error").getBoundingClientRect().bottom<=innerHeight'));
      await capture(`manager-${mode}.png`);
    }
  }
  assert.equal(managerCalls.length, 4, "Uncertain results must not replay the launcher.");
  for (const call of managerCalls) {
    assert.equal(call.python, process.execPath);
    assert.equal(Array.from(call.args).join(" "), "-m verona.agent open-manager");
    assert.equal(call.options.cwd, path.join(__dirname, ".."));
    assert.equal(call.options.timeout, 8000);
    assert.equal(call.options.windowsHide, true);
  }
  const denied = await read('window.veronaMenu.action("zoom",999).then(()=>false,()=>true)');
  assert.equal(denied, true);
  report.checks.push("Real popup Manager clicks exercise controlled child-launch success, explicit failure and unconfirmed response; pending feedback and no replay. Default browser is not launched by this fixture.");
  const sizes = await read(`(()=>{const r=document.body.getBoundingClientRect();return {
    overflow:document.documentElement.scrollWidth>innerWidth,
    unnamed:[...document.querySelectorAll("button")].some(b=>!b.getAttribute("aria-label")),
    tiny:[...document.querySelectorAll("button")].some(b=>b.getBoundingClientRect().width<24||b.getBoundingClientRect().height<24)}})()`);
  assert.deepEqual(sizes, {overflow: false, unnamed: false, tiny: false});
  fixtureArea = {...fixtureArea, width: 300, height: 240};
  head.setContentSize(490, 610);
  await read('document.getElementById("identity").title');
  const longTitle = "Verona | An unusually long head identity that must remain readable | UniformPolygons";
  await head.webContents.executeJavaScript(`document.title=${JSON.stringify(longTitle)};window.veronaDesktop.menuState({
    title:document.title,controls:[{id:"zoom",disabled:false,value:1,min:.35,max:2.3,step:.05},
    {id:"head-opacity",disabled:false,value:60,min:0,max:100,step:5},{id:"pin-overlay",disabled:false,value:false}]})`);
  await waitFor(() => read('document.getElementById("head-name").textContent.startsWith("An unusually")'));
  assert.equal(await read('document.getElementById("identity").getAttribute("aria-label")'), longTitle);
  assert.equal(await read('document.documentElement.scrollWidth>innerWidth'), false);
  await capture("long-identity-narrow.png");
  await popup.webContents.debugger.attach("1.3");
  await popup.webContents.debugger.sendCommand("Emulation.setEmulatedMedia", {features:[{name:"prefers-reduced-transparency",value:"reduce"}]});
  assert.equal(await read('getComputedStyle(document.querySelector(".glass")).backgroundColor'), "rgb(35, 53, 77)");
  await capture("reduced-transparency.png");
  await popup.webContents.debugger.sendCommand("Emulation.setEmulatedMedia", {features:[{name:"forced-colors",value:"active"}]});
  assert.equal(await read('matchMedia("(forced-colors:active)").matches'), true);
  await capture("forced-colors.png");
  await popup.webContents.debugger.detach();
  fixtureArea = screen.getPrimaryDisplay().workArea;
  await read('document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true}))');
  await waitFor(() => BrowserWindow.getAllWindows().length === 1);
  assert.equal(head.webContents.id, headId);
  assert.equal(await head.webContents.executeJavaScript("window.errors.length"), 0);
  assert.deepEqual(calls, [{id: "zoom", value: .9}, {id: "zoom", value: .8}, {id: "zoom", value: 1}, {id: "pin", value: false}]);
  await head.webContents.executeJavaScript('document.getElementById("overlay-toggle").click()');
  await waitFor(() => BrowserWindow.getAllWindows().length === 2);
  popup = BrowserWindow.getAllWindows().find(item => item !== head);
  await waitFor(() => read('document.activeElement?.id==="manager"'));
  popup.webContents.sendInputEvent({type:"keyDown",keyCode:"TAB"});
  popup.webContents.sendInputEvent({type:"keyUp",keyCode:"TAB"});
  await waitFor(() => read('document.activeElement?.id==="close"'));
  popup.emit("blur");
  await waitFor(() => BrowserWindow.getAllWindows().length === 1);
  assert.equal(head.webContents.id, headId);
  report.checks.push("Aligned vector glyphs, explicit100% reset, actual PNG alpha, long identity/narrow layout, keyboard focus, reduced transparency/forced colors, Escape/reopen/blur preserve original head.");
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
