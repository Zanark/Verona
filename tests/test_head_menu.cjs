const {app, BrowserWindow, dialog, ipcMain, screen, session} = require("electron");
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
let terminating = false;
function failFixture(error) {
  if (terminating) { app.exit(1); return; }
  terminating = true;
  report.error = error?.stack || String(error);
  try {
    require("node:fs").mkdirSync(output, {recursive:true});
    require("node:fs").writeFileSync(path.join(output,"menu-report.json"), JSON.stringify(report,null,2));
  } finally { app.exit(1); }
}
process.on("uncaughtException", failFixture);
process.on("unhandledRejection", failFixture);
process.stdout.on("error", failFixture);
process.stderr.on("error", failFixture);
dialog.showErrorBox = (title, message) => failFixture(Error(`${title}: ${message}`));
app.on("window-all-closed", () => {});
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
    <link rel="stylesheet" href="/session-controls.css">
    <style>body{background:repeating-linear-gradient(45deg,#d9e7ff 0 40px,#34486b 40px 80px)}</style>
    <div id="overlay-toolbar"><button id="overlay-toggle">...</button><div id="overlay-options" hidden></div></div>
    <input id="zoom" type="range" min=".35" max="2.3" step=".05" value=".8">
    <input id="head-opacity" type="range" min="0" max="100" step="5" value="85">
    <p id="error" hidden></p><p id="overlay-error" hidden></p>
    <script type="module">import {attachSessionControls} from "/session-controls.mjs";
    window.errors=[];const desktop=window.veronaDesktop;
    document.getElementById("zoom").oninput=()=>desktop.command("zoom",Number(document.getElementById("zoom").value));
    window.fixtureControls=attachSessionControls({...desktop,agentControls:async()=>{}},e=>window.errors.push(e.message));
    </script>`;
  const assets = new Set(["head-menu.html", "head-menu.css", "head-menu.mjs", "session-controls.mjs", "session-controls.css"]);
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
  installHeadMenu({BrowserWindow: class {constructor(options) {
    popupOptions = options;
    const owned = new BrowserWindow(options);
    owned.show = () => owned.showInactive();
    return owned;
  }},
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
  report.focusBoundary = "Fixture popup is non-activating; renderer hover/keys use CDP. Shared desktop focus is not captured or qualified.";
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
  assert.equal(await read('document.getElementById("model-name").textContent'), "Aster / original Claire");
  const variants = {
    claire: "Aster / original Claire", mpfb: "Rowan / native MPFB",
    mark: "Kestrel / original Mark", "reference-structure": "Vale / structural Claire",
    "reference-shell": "Linden / subtle Claire", "male-sharp": "Onyx / sharp-jaw Claire",
  };
  const setTitle = async title => {
    await head.webContents.executeJavaScript(`document.title=${JSON.stringify(title)};
      window.veronaDesktop.menuState({title:document.title,controls:["zoom","head-opacity","pin-overlay"].map(id=>{
        const element=document.getElementById(id);
        return {id,disabled:element.disabled,
          value:element.type==="checkbox"?element.checked:Number(element.value),
          ...(element.type==="checkbox"?{}:{min:Number(element.min),max:Number(element.max),step:Number(element.step)})};
      })})`);
  };
  for (const [model, label] of Object.entries(variants)) {
    await setTitle(`Verona | Synthetic fixture | ${model}`);
    await waitFor(() => read(`document.getElementById("model-name").textContent===${JSON.stringify(label)}`));
    const identity = `Verona | Synthetic fixture | ${label}`;
    assert.equal(await read('document.getElementById("identity").getAttribute("aria-label")'), identity);
    assert.equal(await read('document.getElementById("identity").title'), identity);
    assert.equal(await read('document.getElementById("head-name").textContent'), "Synthetic fixture");
    assert.equal(await read('document.documentElement.scrollWidth>innerWidth'), false);
    assert.equal(await read('getComputedStyle(document.querySelector(".identity-line")).flexWrap'), "nowrap");
    assert.equal(await read('getComputedStyle(document.getElementById("model-name")).fontSize'), "9px");
    assert.equal(await read(`(()=>{
      const head=document.getElementById("head-name").getBoundingClientRect();
      const model=document.getElementById("model-name").getBoundingClientRect();
      return model.left>=head.right && Math.abs((model.top+model.height/2)-(head.top+head.height/2))<1;
    })()`), true, "Head name and small variant must share one line.");
    assert.equal(head.webContents.id, headId);
  }
  await setTitle("Verona | Synthetic | fixture | unknown-model");
  await waitFor(() => read('document.getElementById("model-name").textContent==="unknown-model"'));
  assert.equal(await read('document.getElementById("head-name").textContent'), "Synthetic | fixture");
  await setTitle("Unstructured legacy title");
  await waitFor(() => read('document.getElementById("head-name").textContent==="Unstructured legacy title"'));
  assert.equal(await read('document.getElementById("model-name").hidden'), true);
  await setTitle("Verona | Synthetic fixture | Claire");
  await waitFor(() => read('document.getElementById("model-name").textContent==="Aster / original Claire"'));
  report.checks.push("All six actual model IDs display the Manager variant labels, including accessible identity and title; legacy Claire casing and unknown/unstructured titles remain explicit. No head replacement.");
  assert.match(await read('document.getElementById("manager").innerText'), /Verona Manager/);
  assert.equal(await read('document.body.innerText.includes("Acrylic")'), false);
  assert.match(await read('document.getElementById("fit").getAttribute("aria-label")'), /100%/);
  assert.equal(await read('getComputedStyle(document.getElementById("manager"),"::before").display'), "none",
    "The wide Manager action must not inherit the oversized decorative hover/focus frame.");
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
  if(process.argv.includes("--showcase-only")){
    for(const value of [25,100]){
      await read(`document.getElementById("opacity").value="${value}";
        document.getElementById("opacity").dispatchEvent(new Event("change"))`);
      await waitFor(()=>head.webContents.executeJavaScript(
        `document.getElementById("head-opacity").value==="${value}"`));
      await waitFor(()=>read('!document.getElementById("pin").disabled'));
      await capture(`controls-opacity-${value}.png`);
    }
    report.captureOnly=true;
    report.limits="Current production popup/IPC captures only; remaining alpha, focus, accessibility and closure regression cases were not run in this mode.";
    if(!head.isDestroyed())head.destroy();
    await new Promise(resolve=>server.close(resolve));server=null;
    await fs.writeFile(path.join(output,"menu-report.json"),JSON.stringify(report,null,2));
    app.quit();return;
  }
  const pixels = image.toBitmap();
  const glassSample = await read(`(()=>{const r=document.querySelector(".glass").getBoundingClientRect();
    return {x:r.left+8,y:r.top+r.height/2,width:innerWidth}})()`);
  const glassScale = image.getSize().width/glassSample.width;
  const glassOffset = (Math.floor(glassSample.y*glassScale)*image.getSize().width+
    Math.floor(glassSample.x*glassScale))*4;
  const panelAlpha = pixels[glassOffset+3]/255;
  assert(panelAlpha>0 && panelAlpha<.42, `Panel is too opaque: ${panelAlpha}`);
  report.panelInteriorAlpha = panelAlpha;
  const alpha = {clear: 0, translucent: 0};
  for (let i=3;i<pixels.length;i+=4) {
    if (pixels[i]===0) alpha.clear++;
    else if (pixels[i]<255) alpha.translucent++;
  }
  assert(alpha.clear>0 && alpha.translucent>1000);
  report.alpha = alpha;
  const thumb = await read(`(()=>{const input=document.getElementById("opacity"),r=input.getBoundingClientRect();
    const fraction=(Number(input.value)-Number(input.min))/(Number(input.max)-Number(input.min));
    return {x:r.x+14+(r.width-28)*fraction,y:r.y+r.height/2-7,width:innerWidth}})()`);
  const alphaAt = (x,y) => pixels[(Math.floor(y*glassScale)*image.getSize().width+Math.floor(x*glassScale))*4+3]/255;
  const thumbAlpha = alphaAt(thumb.x,thumb.y), backingAlpha = alphaAt(thumb.x-24,thumb.y);
  assert(Math.abs(thumbAlpha-.7451)<.02, `Restore the original reference thumb translucency, without the 15% reduction: ${thumbAlpha}`);
  report.thumbInteriorAlpha = {thumb:thumbAlpha,backing:backingAlpha};
  await read('document.documentElement.style.backgroundColor="white"');
  const whiteImage = await capture("white-background.png");
  const whitePixels = whiteImage.toBitmap(), imageSize = whiteImage.getSize();
  const samples = await read(`["#head-name","#zoom-value","#model-name"].map(selector=>{
    const node=document.querySelector(selector),r=node.getBoundingClientRect();
    return {selector,x:selector==="#zoom-value"?r.left+6:selector==="#head-name"?r.left-3:r.right-4,y:r.top+r.height/2,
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
  await read('document.getElementById("status").hidden=true');
  const normalHeight = await read('Math.ceil(document.body.getBoundingClientRect().height)');
  await waitFor(() => popup.getSize()[1]===Math.max(160,normalHeight));
  const compact = popup.getSize();
  assert.deepEqual(compact, [380,243], "The variant label must not enlarge the original controls.");
  assert.equal(await read('document.querySelector(".brand")'), null);
  assert.equal(await read('document.getElementById("dismiss").getAttribute("aria-label")'), "Dismiss controls");
  assert.equal(await read('getComputedStyle(document.getElementById("head-name")).fontSize'), "14px");
  assert.equal(await read('document.querySelector("#close .trash-icon").tagName'), "svg");
  assert.equal(await read('document.querySelectorAll("#pin svg rect").length'), 2);
  const destructiveColor = await read('getComputedStyle(document.getElementById("close")).backgroundColor');
  const channels = destructiveColor.match(/[\d.]+/g).map(Number);
  assert(channels[0]>channels[1]*2 && channels[0]>channels[2]*2, "Close needs a red destructive backing.");
  const managerRect = await read(`(()=>{const r=document.getElementById("manager").getBoundingClientRect();
    return {x:Math.round(r.x+r.width/2),y:Math.round(r.y+r.height/2)}})()`);
  const beforeHover = await read('JSON.stringify(document.getElementById("manager").getBoundingClientRect().toJSON())');
  await popup.webContents.debugger.attach("1.3");
  const {root: nativeDOM} = await popup.webContents.debugger.sendCommand("DOM.getDocument", {depth:-1,pierce:true});
  const nativeNode = (node,id) => node.attributes?.some((value,index,all) =>
    index%2===0 && value==="id" && all[index+1]===id) ? node
    : [...(node.children||[]),...(node.shadowRoots||[])].map(child=>nativeNode(child,id)).find(Boolean);
  const nativeThumb = nativeNode(nativeNode(nativeDOM,"opacity"),"thumb");
  assert(nativeThumb, "Native range thumb is missing.");
  const {model: thumbBox} = await popup.webContents.debugger.sendCommand("DOM.getBoxModel", {nodeId:nativeThumb.nodeId});
  assert(thumbBox.width>0 && thumbBox.width===thumbBox.height, "Slider thumb must have equal rendered width and height.");
  const {object: thumbObject} = await popup.webContents.debugger.sendCommand("DOM.resolveNode", {nodeId:nativeThumb.nodeId});
  const {result: thumbRadius} = await popup.webContents.debugger.sendCommand("Runtime.callFunctionOn", {
    objectId:thumbObject.objectId,functionDeclaration:"function(){return getComputedStyle(this).borderRadius}",returnByValue:true});
  assert.equal(thumbRadius.value,"50%", "Equal thumb dimensions need a fully circular border.");
  report.thumbGeometry = {width:thumbBox.width,height:thumbBox.height,borderRadius:thumbRadius.value};
  await read('document.getElementById("opacity").focus()');
  for (const [key, value] of [["ArrowRight",65],["ArrowRight",70],["ArrowLeft",65],["ArrowLeft",60]]) {
    const code = key === "ArrowRight" ? 39 : 37;
    await popup.webContents.debugger.sendCommand("Input.dispatchKeyEvent", {type:"keyDown",key,code:key,windowsVirtualKeyCode:code});
    await popup.webContents.debugger.sendCommand("Input.dispatchKeyEvent", {type:"keyUp",key,code:key,windowsVirtualKeyCode:code});
    await waitFor(() => head.webContents.executeJavaScript(`document.getElementById("head-opacity").value==="${value}"`));
    await waitFor(() => read('!document.getElementById("opacity").disabled&&document.activeElement.id==="opacity"'));
    assert.equal(await read('document.getElementById("opacity").style.getPropertyValue("--range-fill")'), `${value}%`);
  }
  const headBeforeDrag = head.getBounds();
  const dx = headBeforeDrag.x+headBeforeDrag.width+24<fixtureArea.x+fixtureArea.width ? 24 : -24;
  const dy = headBeforeDrag.y+headBeforeDrag.height+12<fixtureArea.y+fixtureArea.height ? 12 : -12;
  const grip = await read(`(()=>{const r=document.getElementById("menu-drag").getBoundingClientRect();
    return {x:r.x+r.width/2,y:r.y+r.height/2}})()`);
  await popup.webContents.debugger.sendCommand("Input.dispatchMouseEvent", {type:"mouseMoved",...grip});
  await popup.webContents.debugger.sendCommand("Input.dispatchMouseEvent", {type:"mousePressed",...grip,button:"left",buttons:1,clickCount:1});
  await popup.webContents.debugger.sendCommand("Input.dispatchMouseEvent", {type:"mouseMoved",x:grip.x+dx,y:grip.y+dy,button:"left",buttons:1});
  await popup.webContents.debugger.sendCommand("Input.dispatchMouseEvent", {type:"mouseReleased",x:grip.x+dx,y:grip.y+dy,button:"left",buttons:0,clickCount:1});
  await waitFor(() => head.getPosition()[0]===headBeforeDrag.x+dx && head.getPosition()[1]===headBeforeDrag.y+dy);
  assert.equal(popup.isDestroyed(), false);
  assert.equal(head.webContents.id, headId);
  assert.match(await read('getComputedStyle(document.getElementById("menu-drag")).backgroundImage'), /radial-gradient/);
  report.checks.push("Glass-thumb native opacity slider preserves repeated keyboard changes/focus and confirmed fill. Renderer pointer drag moves only the owned original head; controls follow without replacement.");
  await popup.webContents.debugger.sendCommand("Input.dispatchMouseEvent", {type:"mouseMoved",...managerRect});
  await waitFor(() => read('document.getElementById("manager").matches(":hover")'));
  assert.equal(await read('getComputedStyle(document.getElementById("manager"),"::before").display'), "none");
  assert.equal(await read('JSON.stringify(document.getElementById("manager").getBoundingClientRect().toJSON())'), beforeHover);
  assert.equal(await read('getComputedStyle(document.getElementById("manager"),"::before").pointerEvents'), "none");
  await capture("hover-lens.png");
  await read('document.documentElement.style.backgroundImage="repeating-linear-gradient(45deg,#d9e7ff 0 32px,#34486b 32px 64px)"');
  await capture("hover-owned-backdrop.png");
  await read('document.documentElement.style.backgroundImage=""');
  await read('document.getElementById("manager").focus()');
  assert.equal(await read('document.getElementById("manager").matches(":focus-visible")'), true);
  assert.equal(await read('getComputedStyle(document.getElementById("manager")).outlineWidth'), "2px");
  assert.equal(await read('getComputedStyle(document.getElementById("manager"),"::before").display'), "none");
  await capture("manager-keyboard-focus.png");
  await read('document.getElementById("smaller").focus()');
  await waitFor(() => read('getComputedStyle(document.getElementById("smaller"),"::before").opacity==="1"'));
  assert.equal(await read('document.getElementById("smaller").matches(":focus-visible")'), true);
  assert.deepEqual(popup.getSize(), compact, "Lens cannot enlarge the native popup.");
  report.compactSize = compact;
  report.checks.push("Low-alpha panel transmits background; native hover and keyboard focus raise a non-intercepting lens without moving hit targets or enlarging the compact window.");
  report.checks.push("Wide Manager keeps the shared glass button surface without the oversized decorative frame on initial focus, hover or keyboard focus; its keyboard outline and neighbouring small-button lens remain intact.");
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
  await popup.webContents.debugger.sendCommand("Emulation.setEmulatedMedia", {features:[{name:"prefers-reduced-motion",value:"reduce"}]});
  assert.equal(await read('getComputedStyle(document.getElementById("manager"),"::before").transitionDuration'), "0s");
  await popup.webContents.debugger.sendCommand("Emulation.setEmulatedMedia", {features:[{name:"prefers-reduced-transparency",value:"reduce"}]});
  assert.equal(await read('getComputedStyle(document.querySelector(".glass")).backgroundColor'), "rgb(35, 53, 77)");
  assert.equal(await read('getComputedStyle(document.getElementById("manager"),"::before").display'), "none");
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
  await read('document.getElementById("dismiss").click()');
  await waitFor(() => BrowserWindow.getAllWindows().length === 1);
  assert.equal(head.webContents.id, headId);
  await head.webContents.executeJavaScript('document.getElementById("overlay-toggle").click()');
  await waitFor(() => BrowserWindow.getAllWindows().length === 2);
  popup = BrowserWindow.getAllWindows().find(item => item !== head);
  await waitFor(() => read('document.activeElement?.id==="manager"'));
  await popup.webContents.debugger.attach("1.3");
  await popup.webContents.debugger.sendCommand("Input.dispatchKeyEvent", {type:"keyDown",key:"Tab",code:"Tab",windowsVirtualKeyCode:9});
  await popup.webContents.debugger.sendCommand("Input.dispatchKeyEvent", {type:"keyUp",key:"Tab",code:"Tab",windowsVirtualKeyCode:9});
  await waitFor(() => read('document.activeElement?.id==="close"'));
  await popup.webContents.debugger.detach();
  popup.emit("blur");
  await waitFor(() => BrowserWindow.getAllWindows().length === 1);
  assert.equal(head.webContents.id, headId);
  const failureSource = (await fs.readFile(path.join(web, "app.js"), "utf8"))
    .match(/function failure\(error\) \{[\s\S]*?\n\}/)[0];
  await head.webContents.insertCSS(await fs.readFile(path.join(web, "style.css"), "utf8"));
  await head.webContents.insertCSS(await fs.readFile(path.join(web, "session-controls.css"), "utf8"));
  await head.webContents.executeJavaScript(`document.documentElement.classList.add("desktop","overlay");
    { const $=id=>document.getElementById(id); ${failureSource};
      failure(new Error("Fixture controls unavailable; inspect before retrying.")); }`);
  await waitFor(() => head.webContents.executeJavaScript(
    'document.getElementById("overlay-toggle").title.includes("last issue")'));
  assert.equal(await head.webContents.executeJavaScript(
    'getComputedStyle(document.getElementById("overlay-error")).display'), "none");
  assert.equal(await head.webContents.executeJavaScript(
    'document.getElementById("overlay-error").hidden'), true);
  await head.webContents.executeJavaScript('document.getElementById("overlay-toggle").click()');
  await waitFor(() => BrowserWindow.getAllWindows().length === 2);
  popup = BrowserWindow.getAllWindows().find(item => item !== head);
  await waitFor(() => read('document.activeElement?.id==="manager"'));
  assert.equal(await read('document.getElementById("error").hidden'), false);
  assert.match(await read('document.getElementById("error").textContent'),
    /Last head issue: Fixture controls unavailable/);
  await head.webContents.executeJavaScript('document.getElementById("error").hidden=true');
  await new Promise(resolve => setTimeout(resolve, 50));
  assert.match(await read('document.getElementById("error").textContent'), /Last head issue:/);
  report.checks.push("Actual failure() keeps raw diagnostics out of the floating face; latest issue remains inspectable inside controls after its original inline alert clears.");
  let headClosed = false;
  head.once("closed", () => { headClosed = true; });
  await read('document.getElementById("close").click()').catch(error => {
    if (!/destroyed|disposed|closed/.test(error.message)) throw error;
  });
  await waitFor(() => headClosed);
  report.checks.push("Compact header contains only head/model, a dotted drag grip and dismiss X. Material-inspired vector icons retain labels; red trash closes the original synthetic head; X/Escape/blur only dismiss controls.");
  report.checks.push("Aligned vector glyphs, explicit100% reset, actual PNG alpha, long identity/narrow layout, keyboard focus, reduced transparency/forced colors, Escape/reopen/blur preserve original head.");
  assert.throws(() => menuState({title:"bad",controls:[{id:"arbitrary",disabled:false}]}));
  const bounds = menuBounds({x:-500,y:50,width:300,height:180},
    {x:500,y:-500}, {x:0,y:0,width:30,height:24});
  assert(bounds.x>=-500 && bounds.x+bounds.width<=-200 && bounds.y>=50 && bounds.y+bounds.height<=230);
  if (!head.isDestroyed()) head.destroy();
  await new Promise(resolve => server.close(resolve)); server = null;
  await fs.writeFile(path.join(output, "menu-report.json"), JSON.stringify(report,null,2));
  console.log(JSON.stringify(report)); app.quit();
}).catch(failFixture);
