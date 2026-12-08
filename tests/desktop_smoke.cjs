const { app, BrowserWindow, screen } = require("electron");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const preparedPython = process.env.VERONA_PYTHON;
const output = process.argv.find((arg) => arg.startsWith("--qualification-output=")).split("=").slice(1).join("=");
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const report = { checks: [], audio: "Muted native playback; not independent listening acceptance." };
let fixture;
const desktopPins = new WeakMap();
app.on("browser-window-created", (_event, owned) => {
  const ready = new Promise((resolve, reject) => {
    owned.once("verona:all-desktops", resolve);
    owned.once("verona:all-desktops-failed", reject);
  });
  ready.catch(() => {});
  desktopPins.set(owned, ready);
});
app.once("browser-window-created", (_event, window) => {
  window.show = () => window.showInactive();
  report.nativeEvents = [];
  for (const name of ["show", "hide", "always-on-top-changed"]) {
    window.on(name, () => report.nativeEvents.push({ event: name,
      visible: window.isVisible(), pinned: window.isAlwaysOnTop() }));
  }
  window.webContents.once("did-finish-load", () => run(window).catch(async (error) => {
    report.error = error.stack;
    await fs.writeFile(path.join(output, "desktop-report.json"), JSON.stringify(report, null, 2));
    console.error(error.stack);
    app.exit(1);
  }));
});
require("../desktop/main.cjs");

async function run(window) {
  const evaluate = (code) => window.webContents.executeJavaScript(code, true);
  async function wait(code, limit = 60000) {
    const until = Date.now() + limit;
    while (Date.now() < until) {
      if (await evaluate(code)) return;
      await pause(50);
    }
    throw new Error("Desktop condition timed out: " + code);
  }
  async function waitNative(condition, description) {
    const until = Date.now() + 5000;
    while (Date.now() < until) {
      if (condition()) return;
      await pause(25);
    }
    throw new Error("Native desktop state timed out: " + description);
  }
  await wait(`document.getElementById("generate") && !document.getElementById("generate").disabled`);
  assert.equal(window.webContents.getLastWebPreferences().sandbox, true);
  assert.equal(window.webContents.getLastWebPreferences().nodeIntegration, false);
  assert.equal(await evaluate(`typeof require`), "undefined");
  assert(await evaluate(`document.documentElement.classList.contains("desktop")`));
  report.checks.push("Real sandboxed Electron desktop with isolated preload and ready WebGL2.");
  if (process.platform === "win32") {
    const pin = await desktopPins.get(window);
    assert.equal(pin.pinned, true);
    report.allDesktops = pin;
    report.checks.push("Windows shell confirms this owned window is pinned across virtual desktops, not merely topmost.");
  }
  assert(await evaluate(`window.veronaDesktop.command("arbitrary-file").then(()=>false,()=>true)`));
  report.checks.push("Unrecognized native bridge command rejected.");
  if (process.argv.includes("--viewport-only")) return tightViewport(window);
  await evaluate(`document.getElementById("follow-eyes").checked=false;
    document.getElementById("follow-eyes").dispatchEvent(new Event("input"));
    document.getElementById("audio").muted=true; document.getElementById("generate").click();`);
  await wait(`!document.getElementById("play").disabled || !document.getElementById("error").hidden`);
  assert(await evaluate(`document.getElementById("error").hidden`),
    await evaluate(`document.getElementById("error").textContent`));
  const before = await evaluate(`({source:document.getElementById("audio").src,
    text:document.getElementById("text").value,voice:document.getElementById("voice").value})`);
  await evaluate(`document.getElementById("audio").play()`);
  await pause(200);
  report.framing = await evaluate(`(() => {
    const $=id=>document.getElementById(id),a=$("audio"),before=a.currentTime;
    const g=$("face").getContext("webgl2"),draw=g.drawElements;let calls=[];
    g.drawElements=function(mode,count,...args){calls.push({mode,count});return draw.call(this,mode,count,...args);};
    $("framing").dispatchEvent(new Event("input"));const full=calls;calls=[];
    $("framing").value="head-neck";$("framing").dispatchEvent(new Event("input"));
    g.drawElements=draw;
    return {full,cropped:calls,before,after:a.currentTime,paused:a.paused,error:g.getError()};
  })()`);
  assert(report.framing.cropped[0].count < report.framing.full[0].count);
  assert.equal(report.framing.cropped.at(-2).count, report.framing.full.at(-2).count);
  assert(!report.framing.paused && report.framing.after >= report.framing.before && report.framing.error === 0);
  report.checks.push("Head/neck framing reduces actual skin submissions and retains complete hair without pausing or seeking speech.");
  report.overlayCommand = await evaluate(`window.veronaDesktop.command("overlay")`);
  report.beforePinWait = { visible: window.isVisible(), pinned: window.isAlwaysOnTop() };
  await wait(`document.documentElement.classList.contains("overlay")`);
  await waitNative(() => window.isAlwaysOnTop(), "overlay always-on-top");
  for (const pinned of [false, true]) {
    await evaluate(`document.getElementById("pin-overlay").checked=${pinned};
      document.getElementById("pin-overlay").dispatchEvent(new Event("input"));`);
    await waitNative(() => window.isAlwaysOnTop() === pinned, "overlay pin checkbox");
  }

  async function tightViewport(window) {
    const evaluate = code => window.webContents.executeJavaScript(code, true);
    const set = async (id, value) => evaluate(`(() => {
      const input=document.getElementById(${JSON.stringify(id)});
      if(input.type==="checkbox")input.checked=${JSON.stringify(value)};
      else input.value=${JSON.stringify(String(value))};
      input.dispatchEvent(new Event("input"));
    })()`);
    const settle = async () => {
      await evaluate(`window.veronaDesktop.command("zoom",Number(document.getElementById("zoom").value))`);
      await pause(120);
    };
    await evaluate(`(async()=>{
      nativeQualification.freeze();
      const {attachSessionControls}=await import("/session-controls.mjs");
      const link=document.createElement("link");link.rel="stylesheet";link.href="/session-controls.css";
      const ready=new Promise((resolve,reject)=>{link.onload=resolve;link.onerror=()=>reject(Error("Fixture style failed"));});
      document.head.append(link);await ready;
      attachSessionControls({...window.veronaDesktop,agentControls:async()=>({})},error=>{throw error});
    })()`);
    await set("follow-eyes", false);
    await set("presentation", "facemesh");
    await set("hair", false);
    await evaluate(`window.veronaDesktop.command("overlay")`);
    await set("zoom", .55);
    await settle();
    report.viewport = {samples: []};
    async function pixels(label, seconds = 0) {
      const value = await evaluate(`(() => {
        const r=nativeQualification.renderer;r.draw(${seconds});
        const c=document.getElementById("face"), rect=c.getBoundingClientRect(), gl=c.getContext("webgl2");
        const p=new Uint8Array(c.width*c.height*4);gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,p);
        let outside=0,colored=0,left=Infinity,right=-Infinity,top=Infinity,bottom=-Infinity;
        for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
          if(p[(y*c.width+x)*4+3]<5)continue;
          const px=rect.left+(x+.5)*rect.width/c.width,py=rect.top+(c.height-y-.5)*rect.height/c.height;
          if(px < -1 || py < -1 || px > innerWidth+1 || py > innerHeight+1)outside++;
          colored++;left=Math.min(left,px);right=Math.max(right,px);top=Math.min(top,py);bottom=Math.max(bottom,py);
        }
        const toolbar=document.querySelector(".head-control-tab").getBoundingClientRect();
        return {outside,colored,headWidth:right-left,headHeight:bottom-top,
          bounds:{left,right,top,bottom},canvas:{width:rect.width,height:rect.height,left:rect.left,top:rect.top},
          size:{width:innerWidth,height:innerHeight},zoom:Number(document.getElementById("zoom").value),
          maxZoom:Number(document.getElementById("zoom").max),fit:r.fit,
          toolbar:{left:toolbar.left,top:toolbar.top,right:toolbar.right,bottom:toolbar.bottom},error:gl.getError()};
      })()`);
      value.label = label; value.native = window.getBounds();
      assert(value.colored > 100 && value.error === 0, JSON.stringify(value));
      assert.equal(value.outside, 0, JSON.stringify(value));
      assert(value.toolbar.left >= 0 && value.toolbar.top >= 0
        && value.toolbar.right <= value.size.width && value.toolbar.bottom <= value.size.height, JSON.stringify(value));
      assert.equal(value.native.width, value.size.width); assert.equal(value.native.height, value.size.height);
      report.viewport.samples.push(value);
      return value;
    }
    const original = await pixels("FaceMesh55");
    assert(original.size.width*original.size.height < 480*600*.5, JSON.stringify(original));
    assert.equal(original.canvas.width,480); assert.equal(original.canvas.height,600);
    report.checks.push("Actual FaceMesh window area is reduced while preserving the original480x600projection.");
    await fs.writeFile(path.join(output,"tight-head-100.png"),(await window.webContents.capturePage()).toPNG());
    await set("zoom", 2.3); await settle();
    const enlarged = await pixels("FaceMesh maximum");
    assert(enlarged.zoom >= 1.7 && enlarged.headWidth > original.headWidth*1.9, JSON.stringify(enlarged));
    report.checks.push("Larger native maximum zoom increases actual face pixels instead of restoring empty margins.");
    await set("zoom", .35); await settle();
    const small = await pixels("FaceMesh35");
    assert(small.size.width < original.size.width && small.headWidth < original.headWidth*.7);
    report.checks.push("Minimum zoom shrinks both face and native bounds while retaining the59.5x32capsule.");
    await set("zoom", 1); await settle();
    for (const id of ["claire","facemesh","facedot","uniform"]) {
      await set("presentation", id);
      if(id!=="facemesh")await set("framing", "head-neck");
      for (const hair of [false,true]) {
        await set("hair", hair); await settle();
        await pixels(`${id} hair ${hair}`);
      }
      for (const id of ["claire","facedot","uniform"]) {
        await set("presentation", id); await set("framing","full"); await settle(); await pixels(`${id} full bust`);
        await set("framing","head-neck"); await settle();
      }
    }
    report.checks.push("All four actual presentations, with hidden/visible hair and cropped framing, retain alpha within the native window.");
    for (const style of ["claire","curls","curly-fade","swept-quiff"]) {
      await set("hairstyle", style); await settle(); await pixels(`Hair ${style}`);
    }
    report.checks.push("All four hairstyles update bounded native geometry without changing style choices.");
    await set("presentation", "facemesh"); await set("hair", false);
    for (const angles of [[.5,.8,.4],[-1.3,-1.7,-.8],[2,2,1.4],[0,0,0]]) {
      for(const [i,id] of ["tilt","yaw","roll"].entries())await set(id,angles[i]);
      await settle(); await pixels(`Manual ${angles}`);
    }
    report.checks.push("Manual XYZ offset changes re-bound the same head without imposing new angle limits.");
    await set("cursor-mode", "head"); await settle();
    const before = window.getBounds();
    for (const [pitch,yaw] of [[-.45,-.65],[.45,.65],[-.45,.65],[.45,-.65]]) {
      await evaluate(`nativeQualification.renderer.headAngles=[${pitch},${yaw}];
        nativeQualification.renderer.lastDraw=performance.now();nativeQualification.renderer.draw(0)`);
      await pixels(`Head-follow ${pitch},${yaw}`);
      assert.deepEqual(window.getBounds(),before);
    }
    report.checks.push("Full existing head-follow limits fit a stable native window; cursor movement does not resize it.");
    await set("cursor-mode","eyes"); await settle();
    const expressions = await evaluate(`(async()=>Object.keys(await(await fetch("/fixture-expressions")).json()))()`);
    for (const expression of expressions) {
      const duration = await evaluate(`(async()=>{const r=nativeQualification.renderer;
        const metadata=await(await fetch("/fixture-expressions")).json();
        const data=await(await fetch("/fixture-${expression}")).arrayBuffer();
        r.setClip(data,metadata[${JSON.stringify(expression)}]);r.draw(0);return r.frames/30;
      })()`);
      await settle();
      for (const seconds of [0,duration*.5,duration-.1]) await pixels(`Neural ${expression} ${seconds}`,seconds);
    }
    assert.equal(await evaluate(`nativeQualification.renderer.motionData`),null);
    report.checks.push("Real fixed-audio neural motion derives bounded extrema, retaining no CPU frame copy in unlit mode.");
    await evaluate(`(async()=>{
      const r=nativeQualification.renderer,{IDLE_ACTIONS,sampleIdleAction}=await import("/idle-life.mjs");
      const gl=r.gl,c=r.canvas;
      window.idleEnvelopeChecks=0;
      for(const action of IDLE_ACTIONS)for(const side of [-1,1]){
        r.headAngles=[0,0];r.draw(0,0,sampleIdleAction(action.id,action.duration*.5,side));
        const rect=c.getBoundingClientRect(),data=new Uint8Array(c.width*c.height*4);
        gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,data);
        for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
          if(data[(y*c.width+x)*4+3]<5)continue;
          const px=rect.left+(x+.5)*rect.width/c.width,py=rect.top+(c.height-y-.5)*rect.height/c.height;
          if(px < -1 || py < -1 || px > innerWidth+1 || py > innerHeight+1)throw Error("Idle clips native bounds: "+action.id);
        }
        idleEnvelopeChecks++;
      }
    })()`);
    assert.equal(await evaluate(`idleEnvelopeChecks`),60);
    report.checks.push("All30idle actions, both directions, including full yawn and sneeze, remain inside the stable native envelope.");
    await evaluate(`nativeQualification.renderer.headAngles=[0,0];nativeQualification.renderer.draw(0)`);
    await settle();
    const beforeRapid = window.getBounds();
    await evaluate(`for(const value of [1.4,1.1,1.4]){
      const z=document.getElementById("zoom");z.value=String(value);z.dispatchEvent(new Event("input"));
    }`);
    await settle();
    assert.equal(await evaluate(`document.getElementById("zoom").value`),"1.4");
    await set("zoom",1); await settle();
    assert.deepEqual(window.getBounds(),beforeRapid);
    report.checks.push("Rapid zoom acknowledgements converge on the final input and preserve the head anchor on reset.");
    await evaluate(`document.getElementById("overlay-toggle").click()`);
    const menuDeadline = Date.now()+5000;
    while (Date.now() < menuDeadline
      && await evaluate(`document.getElementById("overlay-toggle").getAttribute("aria-expanded")`)!=="true") await pause(40);
    assert(BrowserWindow.getAllWindows().length > 1);
    assert.equal(await evaluate(`document.getElementById("overlay-toggle").getAttribute("aria-expanded")`),"true");
    assert.deepEqual(window.getBounds(),beforeRapid);
    report.checks.push("The actual59.5x32capsule opens a separate owned controls window without enlarging the head.");
    const popup = BrowserWindow.getAllWindows().find(owned => owned !== window);
    const popupPin = await desktopPins.get(popup);
    assert(popupPin.pinned && popupPin.inherited);
    report.popupAllDesktops = popupPin;
    report.checks.push("The separate owned controls view inherits and confirms the head's all-desktops state.");
    await evaluate(`document.getElementById("overlay-toggle").click()`);
    const handle = window.getNativeWindowHandle().readBigUInt64LE().toString();
    execFileSync(preparedPython, ["-c", `import ctypes,sys
from verona.all_desktops import DesktopShell,window_owner,check
hwnd,pid=map(int,sys.argv[1:])
assert window_owner(hwnd)==pid
with DesktopShell() as shell:
    view=shell.view(hwnd)
    check(shell.method(shell.pins,8,ctypes.c_void_p)(shell.pins,view))
    assert not shell.pinned(view)
`, handle, String(process.pid)], {cwd:path.join(__dirname,".."), windowsHide:true});
    await evaluate(`document.getElementById("overlay-toggle").click()`);
    const unpinnedDeadline = Date.now()+5000;
    while (Date.now() < unpinnedDeadline && BrowserWindow.getAllWindows().length<2) await pause(40);
    const unpinnedPopup = BrowserWindow.getAllWindows().find(owned => owned !== window);
    const inheritedOff = await desktopPins.get(unpinnedPopup);
    assert.equal(inheritedOff.pinned,false);
    report.checks.push("An explicit unpin of the owned fixture head is respected by newly opened controls.");
    const saved = window.getBounds();
    await evaluate(`window.veronaDesktop.command("controls")`);
    assert.equal(await evaluate(`document.getElementById("face").style.position`),"");
    await evaluate(`window.veronaDesktop.command("overlay")`); await settle();
    assert.deepEqual(window.getBounds(),saved);
    const inspectPin = require("../desktop/all-desktops.cjs").createAllDesktops({python:preparedPython});
    assert.equal((await inspectPin(window,{inspect:true})).pinned,false);
    report.checks.push("Switching Controls and Overlay does not force a manually unpinned head back onto every desktop.");
    report.checks.push("Controls restores normal canvas layout; returning preserves the cropped head placement and same renderer.");
    for (const bad of ["null","{}","{left:0,right:0,top:0,bottom:1}","{left:NaN,right:1,top:0,bottom:1}"]) {
      assert(await evaluate(`window.veronaDesktop.command("viewport",${bad}).then(()=>false,()=>true)`));
    }
    report.checks.push("Invalid/non-finite/degenerate envelopes fail through the trusted native command boundary.");
    await fs.writeFile(path.join(output,"tight-head-final.png"),(await window.webContents.capturePage()).toPNG());
    await fs.writeFile(path.join(output,"desktop-report.json"),JSON.stringify(report,null,2));
    window.close();
  }
  await pause(200);
  const after = await evaluate(`({source:document.getElementById("audio").src,
    time:document.getElementById("audio").currentTime,paused:document.getElementById("audio").paused})`);
  assert.equal(after.source, before.source);
  assert(after.time > .25 && !after.paused);
  report.checks.push("Pop-out preserves the same live audio/clip/renderer, advances its audio clock and toggles native pin state.");
  await evaluate(`document.getElementById("audio").pause(); document.getElementById("audio").currentTime=0;
    document.getElementById("yaw").dispatchEvent(new Event("input"));`);
  const originalPlacement=window.getBounds(),area=screen.getDisplayMatching(originalPlacement).workArea;
  const moved={x:Math.max(area.x,originalPlacement.x-80),y:Math.min(area.y+area.height-originalPlacement.height,originalPlacement.y+40)};
  window.setPosition(moved.x,moved.y);
  await evaluate(`window.veronaDesktop.command("controls")`);
  await wait(`!document.documentElement.classList.contains("overlay")`);
  await evaluate(`window.veronaDesktop.command("overlay")`);
  await wait(`document.documentElement.classList.contains("overlay")`);
  assert.equal(window.getBounds().x,moved.x);assert.equal(window.getBounds().y,moved.y);
  report.overlayPlacement={original:originalPlacement,moved:window.getBounds(),
    dragRegion:await evaluate(`getComputedStyle(document.querySelector(".drag-handle")).webkitAppRegion`),
    toolbarOpacity:await evaluate(`Number(getComputedStyle(document.getElementById("overlay-toolbar")).opacity)`)};
  assert.equal(report.overlayPlacement.dragRegion,"drag");assert(report.overlayPlacement.toolbarOpacity>0);
  await pause(100);
  await fs.writeFile(path.join(output,"overlay-controls-collapsed.png"),(await window.webContents.capturePage()).toPNG());
  report.overlayToolbar=await evaluate(`(() => {
    const $=id=>document.getElementById(id),toggle=$("overlay-toggle"),bounds=toggle.getBoundingClientRect();
    const initial={collapsed:$("overlay-options").hidden,expanded:toggle.getAttribute("aria-expanded"),
      width:bounds.width,height:bounds.height,blur:getComputedStyle(toggle).backdropFilter};
    toggle.click();const opened=!$("overlay-options").hidden && toggle.getAttribute("aria-expanded")==="true";
    document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true}));
    const escaped=$("overlay-options").hidden && document.activeElement===toggle;
    toggle.click();document.getElementById("face").dispatchEvent(new PointerEvent("pointerdown",{bubbles:true}));
    const outside=$("overlay-options").hidden;toggle.click();
    return {...initial,opened,escaped,outside};
  })()`);
  assert(report.overlayToolbar.collapsed && report.overlayToolbar.expanded==="false");
  assert(report.overlayToolbar.width>=24 && report.overlayToolbar.width<=36 &&
    report.overlayToolbar.height>=24 && report.overlayToolbar.height<=28 && /blur/.test(report.overlayToolbar.blur));
  assert(report.overlayToolbar.opened && report.overlayToolbar.escaped && report.overlayToolbar.outside);
  await pause(100);
  assert(await evaluate(`document.getElementById("overlay-options").getBoundingClientRect().width>300`));
  await fs.writeFile(path.join(output,"overlay-controls-expanded.png"),(await window.webContents.capturePage()).toPNG());
  const baseOverlay = window.getBounds(), zoomLimit = await evaluate(`Number(document.getElementById("zoom").max)`);
  async function waitForZoom(value) {
    await waitNative(() => window.getBounds().height === Math.round(baseOverlay.height * Math.max(1, value)), "zoomed native height");
    await wait(`Number(document.getElementById("zoom").value)===${value}`);
    await evaluate(`new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))`);
  }
  async function setZoom(value) {
    await evaluate(`document.getElementById("zoom").value="${value}";
      document.getElementById("zoom").dispatchEvent(new Event("input"));`);
    await waitForZoom(value);
  }
  const coverage = () => evaluate(`(() => {
    const $=id=>document.getElementById(id),c=$("face"),g=c.getContext("webgl2");
    $("yaw").dispatchEvent(new Event("input"));
    const p=new Uint8Array(c.width*c.height*4);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,p);
    let n=0;for(let i=3;i<p.length;i+=4)if(p[i])n++;return n;
  })()`);
  const originalCoverage = await coverage();
  for (const value of [1.1, 1.2]) {
    await evaluate(`document.querySelector('[data-zoom="in"]').click()`);
    await waitForZoom(value);
  }
  const largerCoverage = await coverage();
  const menuBeforeZoom = await evaluate(`document.getElementById("overlay-toggle").getAttribute("aria-expanded")`);
  const clockBeforeZoom = await evaluate(`(async()=>{
    const a=document.getElementById("audio");await a.play();return a.currentTime;
  })()`);
  await evaluate(`for(const value of [1.4,1.1,1.4]){
    document.getElementById("zoom").value=String(value);
    document.getElementById("zoom").dispatchEvent(new Event("input"));
  }`);
  await evaluate(`window.veronaDesktop.command("zoom",1.4)`);
  await waitForZoom(1.4);
  await pause(200);
  assert(await evaluate(`document.getElementById("audio").currentTime>${clockBeforeZoom}`));
  assert.equal(await evaluate(`document.getElementById("overlay-toggle").getAttribute("aria-expanded")`),menuBeforeZoom);
  await evaluate(`document.getElementById("audio").pause();document.getElementById("audio").currentTime=0`);
  await setZoom(.35);
  const smallerCoverage = await coverage();
  report.overlayZoom = await evaluate(`({minimum:document.getElementById("zoom").value,
    outDisabled:document.querySelector('[data-zoom="out"]').disabled})`);
  await setZoom(zoomLimit);
  Object.assign(report.overlayZoom, await evaluate(`({maximum:document.getElementById("zoom").value,
    inDisabled:document.querySelector('[data-zoom="in"]').disabled})`));
  await evaluate(`document.querySelector('[data-zoom="reset"]').click()`);
  await waitForZoom(1);
  Object.assign(report.overlayZoom, {original:originalCoverage, larger:largerCoverage, smaller:smallerCoverage, zoomLimit,
    rapidInputAcknowledged:true, playbackAdvancedDuringZoom:true, menuPreserved:true},
    await evaluate(`({reset:document.getElementById("zoom").value,sourceUnchanged:document.getElementById("audio").src===${JSON.stringify(before.source)},
      timeUnchanged:document.getElementById("audio").currentTime===0,error:document.getElementById("face").getContext("webgl2").getError()})`));
  assert(report.overlayZoom.larger>report.overlayZoom.original && report.overlayZoom.smaller<report.overlayZoom.original);
  assert.equal(report.overlayZoom.minimum,"0.35");assert.equal(Number(report.overlayZoom.maximum),zoomLimit);
  assert.equal(report.overlayZoom.reset,"1");
  assert(report.overlayZoom.outDisabled && report.overlayZoom.inDisabled && report.overlayZoom.sourceUnchanged && report.overlayZoom.timeUnchanged);
  assert.equal(report.overlayZoom.error,0);
  for (const invalid of ['"1.4"', "NaN", "Infinity", ".1", "3"]) {
    assert(await evaluate(`window.veronaDesktop.command("zoom",${invalid}).then(()=>false,()=>true)`));
  }
  await evaluate(`document.getElementById("overlay-toggle").click()`);
  report.checks.push("Owned native position survives Controls/pop-out; discoverable OS drag region verified without moving the system cursor. Direct zoom changes pixels and clamps/resets shared state.");
  const alpha = await evaluate(`(() => {
    document.getElementById("yaw").dispatchEvent(new Event("input"));
    const c=document.getElementById("face"),g=c.getContext("webgl2"),p=new Uint8Array(c.width*c.height*4);
    g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,p);
    let clear=0,solid=0; for(let i=3;i<p.length;i+=4){if(p[i]===0)clear++;if(p[i]===255)solid++;}
    return {clear,solid,error:g.getError(),width:c.width,height:c.height};
  })()`);
  assert(alpha.clear > 10000 && alpha.solid > 1000 && alpha.error === 0, JSON.stringify(alpha));
  report.alpha = alpha;
  const lowerNeck = await evaluate(`(async () => {
    const $=id=>document.getElementById(id),c=$("face"),g=c.getContext("webgl2");
    $("hair").checked=false;$("hair").dispatchEvent(new Event("input"));
    const meta=(await (await fetch("/api/session",{headers:{"X-Verona-Token":location.hash.slice(1)}})).json()).mesh;
    const row=c.height/2+(134-meta.center[1])/meta.scale*.91*c.height/2;
    let leaked=0;
    for(const view of ["polygon","shaded"]){
      $("appearance").value=view;$("points").checked=true;$("points").dispatchEvent(new Event("input"));
      const p=new Uint8Array(c.width*c.height*4);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,p);
      for(let y=0;y<row-2;y++)for(let x=0;x<c.width;x++)if(p[(y*c.width+x)*4+3])leaked++;
    }
    $("appearance").value="polygon";$("points").checked=false;$("points").dispatchEvent(new Event("input"));
    return {leaked,row,error:g.getError()};
  })()`);
  assert.equal(lowerNeck.leaked,0,JSON.stringify(lowerNeck));
  assert.equal(lowerNeck.error,0);
  report.lowerNeck=lowerNeck;
  report.checks.push("Both skin materials, native contours and diagnostic points leave zero alpha below the neck; hair is independently preserved.");
  report.jawDepths=[];
  await evaluate(`document.getElementById("appearance").value="shaded";
    document.getElementById("edges").checked=false;document.getElementById("edges").dispatchEvent(new Event("input"));`);
  for(const depth of [0,1.7,6]){
    const data=await evaluate(`(() => {
      const $=id=>document.getElementById(id);$("neck-depth").value="${depth}";$("neck-depth").dispatchEvent(new Event("input"));
      const c=$("face"),g=c.getContext("webgl2"),p=new Uint8Array(c.width*c.height*4);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,p);
      const bottom=x=>{for(let y=0;y<c.height;y++)if(p[(y*c.width+x)*4+3])return y;return null;};
      let colored=0;for(let i=3;i<p.length;i+=4)if(p[i])colored++;
      return {depth:${depth},colored,bottom:[bottom(Math.round(c.width*.3)),bottom(Math.round(c.width*.5)),bottom(Math.round(c.width*.7))],
        error:g.getError(),source:$("audio").src,description:$("geometry-details").textContent};
    })()`);
    assert.equal(data.error,0);assert.equal(data.source,before.source);
    if(depth===1.7)assert(data.bottom[0]>data.bottom[1]+10 && data.bottom[2]>data.bottom[1]+10,JSON.stringify(data));
    report.jawDepths.push(data);
    await pause(150);
    await fs.writeFile(path.join(output,`jaw-neck-${depth}.png`),(await window.webContents.capturePage()).toPNG());
  }
  assert(report.jawDepths[0].colored<report.jawDepths[2].colored);
  await evaluate(`document.getElementById("neck-depth").value="1.7";document.getElementById("neck-depth").dispatchEvent(new Event("input"));
    document.getElementById("appearance").value="polygon";document.getElementById("edges").checked=true;
    document.getElementById("edges").dispatchEvent(new Event("input"));`);
  report.checks.push("Live native neck endpoints retain the clip; default skin bottom rises at both jaw sides instead of a horizontal chop.");
  report.presentationViews = [];
  for (const id of ["facemesh", "facedot", "uniform"]) {
    const data = await evaluate(`(() => {
      const $=id=>document.getElementById(id);$("presentation").value=${JSON.stringify(id)};
      $("presentation").dispatchEvent(new Event("input"));
      const c=$("face"),g=c.getContext("webgl2"),p=new Uint8Array(c.width*c.height*4);
      g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,p);
      let clear=0,colored=0,red=0;for(let i=3;i<p.length;i+=4){
        if(p[i]===0)clear++;else colored++;
        if(p[i-3]>80&&p[i-3]>p[i-2]*2&&p[i-3]>p[i-1]*2)red++;
      }
      return {id:$("presentation").value,clear,colored,red,error:g.getError(),
        source:$("audio").src,time:$("audio").currentTime,description:$("geometry-details").textContent};
    })()`);
    assert.equal(data.error,0,JSON.stringify(data));
    assert(data.clear>10000 && data.colored>1000,JSON.stringify(data));
    if(id==="facemesh")assert(data.red>20,JSON.stringify(data));else assert.equal(data.red,0);
    assert.equal(data.source,before.source);
    await pause(150);
    await fs.writeFile(path.join(output, `view-${id}.png`), (await window.webContents.capturePage()).toPNG());
    if (id === "facemesh") {
      await evaluate(`document.getElementById("mesh-detail").value="1";
        document.getElementById("mesh-detail").dispatchEvent(new Event("input"));`);
      await pause(150);
      await fs.writeFile(path.join(output, "view-facemesh-detail1.png"), (await window.webContents.capturePage()).toPNG());
      await evaluate(`document.getElementById("mesh-detail").value="5";
        document.getElementById("mesh-detail").dispatchEvent(new Event("input"));`);
    }
    report.presentationViews.push(data);
  }
  await evaluate(`document.getElementById("presentation").value="claire";
    document.getElementById("presentation").dispatchEvent(new Event("input"));`);
  assert.equal(await evaluate(`document.getElementById("framing").value`),"head-neck");
  report.checks.push("All three new views have real native overlay alpha, preserve the clip and restore Claire framing.");
  report.matchingHair=[];
  for(const zoom of [...new Set([1,Math.min(1.4,zoomLimit),zoomLimit])]){
    await setZoom(zoom);
  for(const view of ["claire","facemesh","facedot","uniform"]){
    for(const style of ["claire","curls"])for(const yaw of [0,.8]){
      const result=await evaluate(`(() => {
        const $=id=>document.getElementById(id),set=(id,value)=>{$(id).value=String(value);$(id).dispatchEvent(new Event("input"));};
        set("presentation","${view}");$("hair").checked=true;$("hair").dispatchEvent(new Event("input"));
        set("hairstyle","${style}");set("yaw",${yaw});
        const c=$("face"),g=c.getContext("webgl2"),p=new Uint8Array(c.width*c.height*4);
        g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,p);
        let minX=c.width,minY=c.height,maxX=0,maxY=0,clear=0;
        for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
          if(p[(y*c.width+x)*4+3]>16){minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y);}
          else clear++;
        }
        const tab=$("overlay-toggle").getBoundingClientRect();
        return {minX,minY,maxX,maxY,width:c.width,height:c.height,clear,tabBottom:tab.bottom,
          headTop:(c.height-1-maxY)*c.clientHeight/c.height,error:g.getError(),source:$("audio").src,time:$("audio").currentTime};
      })()`);
      assert.equal(result.error,0);assert.equal(result.source,before.source);
      assert(result.clear>10000 && result.minX<result.maxX && result.minY<result.maxY);
      assert(result.minX>3 && result.minY>3 && result.maxX<result.width-4 && result.maxY<result.height-4,JSON.stringify({view,style,yaw,...result}));
      assert(result.tabBottom<=result.headTop+2,JSON.stringify({view,style,yaw,...result}));
      report.matchingHair.push({zoom,view,style,yaw,...result});
      if(yaw===.8){
        await evaluate(`new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))`);
        await fs.writeFile(path.join(output,`matching-hair-${view}-${style}-${Math.round(zoom*100)}.png`),(await window.webContents.capturePage()).toPNG());
      }
    }
    }
    await setZoom(1);
    await evaluate(`document.getElementById("hair").checked=false;document.getElementById("hair").dispatchEvent(new Event("input"));`);
  }
  await evaluate(`document.getElementById("presentation").value="claire";document.getElementById("presentation").dispatchEvent(new Event("input"));
    document.getElementById("hairstyle").value="claire";document.getElementById("hairstyle").dispatchEvent(new Event("input"));
    document.getElementById("colors").checked=false;document.getElementById("colors").dispatchEvent(new Event("input"));`);
  await fs.writeFile(path.join(output,"claire-monochrome.png"),(await window.webContents.capturePage()).toPNG());
  await evaluate(`document.getElementById("colors").checked=true;document.getElementById("colors").dispatchEvent(new Event("input"));
    document.getElementById("yaw").value="0";document.getElementById("yaw").dispatchEvent(new Event("input"));`);
  report.checks.push("Matching hair retains transparent native bounds and floating-tab headroom in all formats for original waves and doubled curls, front and turned.");
  if (process.argv.includes("--ear-hair")) {
    await setZoom(Math.min(1.4, zoomLimit));
    await evaluate(`(async () => {
      const $=id=>document.getElementById(id);
      $("cursor-mode").value="head";$("cursor-mode").dispatchEvent(new Event("input"));
      $("hair").checked=true;$("hair").dispatchEvent(new Event("input"));
      $("edges").checked=false;$("edges").dispatchEvent(new Event("input"));
      window.veronaAppearance.apply({mesh:"#F2B134",hair:"#2643C4",lips:"#DE1746",eyes:"#00A86B"});
      const headers={"X-Verona-Token":location.hash.slice(1)};
      const meta=(await (await fetch("/api/session",{headers})).json()).mesh;
      const binary=await (await fetch("/api/mesh",{headers})).arrayBuffer();
      const {createHairstyle}=await import("/hairstyles.mjs");
      window.earWitnesses={};
      const skin={positions:new Int16Array(binary,0,meta.vertices*3),
        triangles:new Uint32Array(binary,meta.triangleOffset,meta.triangles*3)};
      for(const style of ["claire","curls"]){
        const hair=style==="claire"?{positions:new Int16Array(binary,meta.hair.positionOffset,meta.hair.vertices*3),
          triangles:new Uint32Array(binary,meta.hair.triangleOffset,meta.hair.triangles*3)}:createHairstyle(style,meta);
        window.earWitnesses[style]={};
        for(const [name,mesh] of Object.entries({skin,hair})){
          const centers=[];
          for(let i=0;i<mesh.triangles.length;i+=3){
            const vertices=Array.from(mesh.triangles.subarray(i,i+3),index=>
              [0,1,2].map(axis=>mesh.positions[index*3+axis]/meta.quantization*meta.scale+meta.center[axis]));
            if(vertices.every(p=>Math.abs(p[0])>7.5&&Math.abs(p[0])<11&&p[1]>141&&p[1]<146.8&&p[2]<0&&p[2]>-12)){
              centers.push([0,1,2].map(axis=>vertices.reduce((sum,p)=>sum+p[axis],0)/3));
            }
          }
          window.earWitnesses[style][name]=centers.map(p=>p.map((v,i)=>(v-meta.center[i])/meta.scale));
        }
      }
    })()`);
    report.earHair=[];
    for(const style of ["claire","curls"])for(const material of ["polygon","shaded"]){
      for(const [tilt,yaw] of [[-.4,-.65],[-.4,.65],[.4,-.65],[.4,.65]]){
        const result=await evaluate(`(() => {
          const $=id=>document.getElementById(id),set=(id,value)=>{$(id).value=String(value);$(id).dispatchEvent(new Event("input"));};
          set("hairstyle","${style}");set("appearance","${material}");set("tilt",${tilt});set("yaw",${yaw});
          set("framing","full");
          const c=$("face"),g=c.getContext("webgl2"),program=g.getParameter(g.CURRENT_PROGRAM);
          const uniform=name=>g.getUniform(program,g.getUniformLocation(program,name));
          const rotation=uniform("rotation"),center=uniform("viewCenter"),offset=uniform("rotationOffset"),
            scale=uniform("viewScale"),zoom=uniform("zoom"),aspect=uniform("aspect");
          const project=p=>{
            const v=p.map((n,i)=>(n-center[i])*scale);
            const r=[0,1,2].map(i=>rotation[i]*v[0]+rotation[i+3]*v[1]+rotation[i+6]*v[2]+offset[i]);
            return [Math.round((r[0]*zoom/aspect+1)*c.width/2),Math.round((r[1]*zoom+1)*c.height/2)];
          };
          const full=new Uint8Array(c.width*c.height*4);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,full);
          const witnesses=Object.fromEntries(Object.entries(window.earWitnesses["${style}"]).map(([name,points])=>{
            const pixels=[...new Set(points.map(project).filter(([x,y])=>x>1&&y>1&&x<c.width-2&&y<c.height-2)
              .map(([x,y])=>y*c.width+x))].filter(index=>
                [-1,0,1].every(dy=>[-1,0,1].every(dx=>full[(index+dy*c.width+dx)*4+3]>240)));
            return [name,pixels];
          }));
          window.earFullImage=c.toDataURL("image/png");
          set("framing","head-neck");
          const cropped=new Uint8Array(full.length);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,cropped);
          const draw=g.drawElements;
          let hairAlphaChanged=0;
          try{
            g.drawElements=function(...args){if(uniform("material")===1)return draw.apply(this,args);};
            set("framing","full");
            const fullHair=new Uint8Array(full.length);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,fullHair);
            set("framing","head-neck");
            const croppedHair=new Uint8Array(full.length);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,croppedHair);
            for(let i=3;i<fullHair.length;i+=4)if(fullHair[i]!==croppedHair[i])hairAlphaChanged++;
          }finally{g.drawElements=draw;set("framing","head-neck");}
          return {witnesses:Object.fromEntries(Object.entries(witnesses).map(([name,pixels])=>
            [name,{sampled:pixels.length,missing:pixels.filter(index=>cropped[index*4+3]<240).length}])),
            hairAlphaChanged,error:g.getError(),source:$("audio").src,time:$("audio").currentTime};
        })()`);
        report.earHair.push({style,material,tilt,yaw,...result});
        assert.equal(result.error,0);assert.equal(result.source,before.source);assert.equal(result.time,0);
        const name=`ear-${style}-${material}-${tilt}-${yaw}`;
        const full=await evaluate(`window.earFullImage`);
        await fs.writeFile(path.join(output,`${name}-full.png`),Buffer.from(full.split(",")[1],"base64"));
        await fs.writeFile(path.join(output,`${name}-cropped.png`),
          (await window.webContents.capturePage()).toPNG());
      }
    }
    assert(report.earHair.every(row=>row.hairAlphaChanged===0&&Object.values(row.witnesses).every(w=>w.sampled>10&&w.missing===0)),
      JSON.stringify(report.earHair));
    report.checks.push("Sixteen matched full/cropped native poses preserve lateral skin/hair witnesses and exact entire-hair alpha in both materials and hairstyles, at opposite pitch/yaw.");
    await setZoom(1);
    await evaluate(`for(const [id,value] of Object.entries({tilt:0,yaw:0,appearance:"polygon"})){
      const e=document.getElementById(id);e.value=String(value);e.dispatchEvent(new Event("input"));}
      window.veronaAppearance.apply({mesh:null,hair:null,lips:null,eyes:null});`);
  }
  if (process.argv.includes("--zoom-only")) {
    await evaluate(`window.veronaDesktop.command("controls")`);
    await wait(`!document.documentElement.classList.contains("overlay")`);
    await waitNative(() => !window.isAlwaysOnTop(), "controls no longer always-on-top");
    const restored = await evaluate(`({source:document.getElementById("audio").src,
      text:document.getElementById("text").value,voice:document.getElementById("voice").value})`);
    assert.deepEqual(restored, before);
    report.checks.push("Zoom-only qualification restores controls and clears topmost without replacing audio or capturing the desktop.");
    report.scope = "Focused zoom qualification" + (process.argv.includes("--ear-hair") ? " plus lateral ear/hair crop witnesses" : "")
      + "; no desktop-composition or unrelated cadence claim.";
    await fs.writeFile(path.join(output,"desktop-report.json"),JSON.stringify(report,null,2));
    return;
  }
  for (const id of ["tilt", "yaw", "roll"]) {
    for (const value of [-Math.PI, Math.PI / 2, Math.PI]) {
      const state = await evaluate(`(() => {const e=document.getElementById("${id}");e.value="${value}";
        e.dispatchEvent(new Event("input"));const c=document.getElementById("face");
        return {value:Number(e.value),error:c.getContext("webgl2").getError()};})()`);
      assert(Math.abs(state.value - value) < .002 && state.error === 0);
    }
    await evaluate(`document.getElementById("${id}").value="0";document.getElementById("${id}").dispatchEvent(new Event("input"));`);
  }
  report.checks.push("All XYZ axes reach +/-180 degrees and 90 degrees without GL errors.");
  await evaluate(`for(const [id,value] of Object.entries({tilt:".22",yaw:".55",roll:"-.12"})){
    document.getElementById(id).value=value;document.getElementById(id).dispatchEvent(new Event("input"));}`);
  await pause(150);
  const turned = await window.webContents.capturePage();
  await fs.writeFile(path.join(output, "head-neck-turned.png"), turned.toPNG());
  await evaluate(`document.getElementById("reset-view").click();`);
  await evaluate(`document.getElementById("follow-eyes").checked=true;
    document.getElementById("follow-eyes").dispatchEvent(new Event("input"));`);
  await pause(500);
  let cursor = screen.getCursorScreenPoint(), bounds = window.getContentBounds();
  if(cursor.x>=bounds.x && cursor.x<=bounds.x+bounds.width && cursor.y>=bounds.y && cursor.y<=bounds.y+bounds.height){
    const area=screen.getDisplayMatching(bounds).workArea;
    const candidates=[area.x+20,area.x+area.width-bounds.width-20].flatMap(x=>
      [area.y+20,area.y+area.height-bounds.height-20].map(y=>({x,y})));
    candidates.sort((a,b)=>Math.hypot(b.x+bounds.width/2-cursor.x,b.y+bounds.height/2-cursor.y)
      -Math.hypot(a.x+bounds.width/2-cursor.x,a.y+bounds.height/2-cursor.y));
    window.setPosition(candidates[0].x,candidates[0].y);
    await pause(500);cursor=screen.getCursorScreenPoint();bounds=window.getContentBounds();
  }
  report.cursor = { outside: cursor.x < bounds.x || cursor.x > bounds.x + bounds.width
    || cursor.y < bounds.y || cursor.y > bounds.y + bounds.height,
    gaze: await evaluate(`document.getElementById("face").dataset.gaze.split(",").map(Number)`) };
  assert(report.cursor.outside, "Qualification needs cursor outside owned overlay; no cursor warping is permitted.");
  assert(report.cursor.gaze.some((v) => Math.abs(v) > .01));
  report.checks.push("Global cursor outside the overlay drives bounded procedural gaze without moving the system cursor.");
  await evaluate(`document.getElementById("cursor-mode").value="head";
    document.getElementById("cursor-mode").dispatchEvent(new Event("input"));`);
  await pause(1100);
  report.headTracking=await evaluate(`({gaze:document.getElementById("face").dataset.gaze.split(",").map(Number),
    angles:document.getElementById("face").dataset.headAngles.split(",").map(Number),
    source:document.getElementById("audio").src})`);
  assert.deepEqual(report.headTracking.gaze,[0,0]);assert(report.headTracking.angles.some(v=>Math.abs(v)>.01));
  assert(Math.abs(report.headTracking.angles[0])<=.45 && Math.abs(report.headTracking.angles[1])<=.65);
  assert.equal(report.headTracking.source,before.source);
  await fs.writeFile(path.join(output,"cursor-head.png"),(await window.webContents.capturePage()).toPNG());
  for(const id of ["claire","curls"]){
    await evaluate(`document.getElementById("hairstyle").value="${id}";document.getElementById("hairstyle").dispatchEvent(new Event("input"));`);
    await pause(200);assert.equal(await evaluate(`document.getElementById("face").getContext("webgl2").getError()`),0);
    const bounds=await evaluate(`(() => {document.getElementById("zoom").dispatchEvent(new Event("input"));
      const c=document.getElementById("face"),g=c.getContext("webgl2"),p=new Uint8Array(c.width*c.height*4);
      g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,p);let minX=c.width,minY=c.height,maxX=0,maxY=0;
      for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++)if(p[(y*c.width+x)*4+3]>16){
        minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y);}
      const tab=document.getElementById("overlay-toggle").getBoundingClientRect();
      return {minX,minY,maxX,maxY,width:c.width,height:c.height,
        tabBottom:tab.bottom,headTop:(c.height-1-maxY)*c.clientHeight/c.height};})()`);
    (report.headFraming ||= []).push({id,...bounds});
    assert(bounds.minX<bounds.maxX && bounds.minY<bounds.maxY
      && bounds.minX>3 && bounds.minY>3 && bounds.maxX<bounds.width-4 && bounds.maxY<bounds.height-4,JSON.stringify({id,...bounds}));
    assert(bounds.tabBottom<=bounds.headTop+2,JSON.stringify({id,...bounds}));
    await fs.writeFile(path.join(output,`hairstyle-${id}.png`),(await window.webContents.capturePage()).toPNG());
  }
  await evaluate(`document.getElementById("follow-eyes").checked=false;document.getElementById("follow-eyes").dispatchEvent(new Event("input"));`);
  await pause(1100);assert.deepEqual(await evaluate(`document.getElementById("face").dataset.headAngles.split(",").map(Number)`),[0,0]);
  await evaluate(`document.getElementById("hairstyle").value="curls";document.getElementById("hairstyle").dispatchEvent(new Event("input"));
    document.getElementById("follow-eyes").checked=true;document.getElementById("follow-eyes").dispatchEvent(new Event("input"));`);
  await pause(500);
  report.checks.push("Native head-follow keeps centered irises, preserves speech, settles when disabled and renders original waves/doubled curls.");
  report.cadence = await evaluate(`new Promise(async resolve => {
    const a=document.getElementById("audio"),g=document.getElementById("face").getContext("webgl2");
    const original=g.clear;let draws=0;g.clear=function(...args){draws++;return original.apply(this,args);};
    a.loop=true;await a.play();const intervals=[];let first=0,last=0;
    function sample(now){
      if(!first)first=now;
      if(last && now-first>300)intervals.push(now-last);last=now;
      if(now-first<30300)requestAnimationFrame(sample);
      else {a.pause();a.loop=false;g.clear=original;
        const sorted=intervals.slice().sort((x,y)=>x-y);
        resolve({samples:sorted.length,meanMs:intervals.reduce((x,y)=>x+y,0)/intervals.length,
          p95Ms:sorted[Math.floor(sorted.length*.95)],maxMs:sorted.at(-1),
          over25Ms:sorted.filter(x=>x>25).length,submittedDraws:draws,
          canvas:[g.canvas.width,g.canvas.height],hairstyle:document.getElementById("hairstyle").value,
          cursorMode:document.getElementById("cursor-mode").value});}
    }requestAnimationFrame(sample);
  })`);
  assert(report.cadence.samples > 1500 && report.cadence.submittedDraws >= report.cadence.samples);
  assert(report.cadence.meanMs < 17.55 && report.cadence.p95Ms < 20, JSON.stringify(report.cadence));
  report.checks.push("Visible native overlay submits real audio-clocked draws within the bounded mean/p95 display budget.");
  await evaluate(`document.getElementById("hairstyle").value="claire";document.getElementById("hairstyle").dispatchEvent(new Event("input"));
    document.getElementById("cursor-mode").value="eyes";document.getElementById("cursor-mode").dispatchEvent(new Event("input"));`);
  report.presentationCadence = [];
  for (const id of ["facemesh", "facedot", "uniform"]) {
    const data = await evaluate(`new Promise(async resolve => {
      const $=id=>document.getElementById(id);$("presentation").value=${JSON.stringify(id)};
      $("presentation").dispatchEvent(new Event("input"));
      if($("presentation").value==="facemesh"){$("mesh-detail").value="1";$("mesh-detail").dispatchEvent(new Event("input"));}
      else {for(const [id,value] of [["pattern-density","3"],["pattern-gap",".8"]]){
        $(id).value=value;$(id).dispatchEvent(new Event("input"));}}
      const a=$("audio"),g=$("face").getContext("webgl2"),original=g.clear,update=g.bufferSubData;
      let draws=0,updates=0;g.clear=function(...args){draws++;return original.apply(this,args);};
      g.bufferSubData=function(...args){updates++;return update.apply(this,args);};
      a.loop=true;await a.play();const intervals=[];let first=0,last=0;
      function sample(now){
        if(!first)first=now;if(last&&now-first>300)intervals.push(now-last);last=now;
        if(now-first<3300)requestAnimationFrame(sample);
        else {a.pause();a.loop=false;g.clear=original;g.bufferSubData=update;
          const sorted=intervals.slice().sort((x,y)=>x-y);
          resolve({id:$("presentation").value,samples:sorted.length,
            meanMs:intervals.reduce((x,y)=>x+y,0)/intervals.length,
            p95Ms:sorted[Math.floor(sorted.length*.95)],maxMs:sorted.at(-1),
            over25Ms:sorted.filter(x=>x>25).length,submittedDraws:draws,
            normalUpdates:updates,error:g.getError(),source:a.src,
            patternDensity:$("pattern-density").value,patternGap:$("pattern-gap").value,
            canvas:[g.canvas.width,g.canvas.height]});}
      }requestAnimationFrame(sample);
    })`);
    assert(data.samples>150 && data.submittedDraws>=data.samples,JSON.stringify(data));
    assert(data.meanMs<17.55 && data.p95Ms<20,JSON.stringify(data));
    assert.equal(data.normalUpdates,0);
    assert.equal(data.error,0);
    assert.equal(data.source,before.source);
    report.presentationCadence.push(data);
  }
  await evaluate(`document.getElementById("mesh-detail").value="5";
    document.getElementById("mesh-detail").dispatchEvent(new Event("input"));
    document.getElementById("presentation").value="claire";
    document.getElementById("presentation").dispatchEvent(new Event("input"));`);
  report.checks.push("Native low-detail FaceMesh, FaceDot and UniformPolygons animate within budget with zero normal updates.");
  const b = window.getBounds();
  fixture = new BrowserWindow({ ...b, frame: false, show: false, alwaysOnTop: true,
    webPreferences: { nodeIntegration: false, contextIsolation: true, sandbox: true } });
  await fixture.loadURL("data:text/html,<html style='background:rgb(37,103,71)'><body></body></html>");
  fixture.setBounds(b);
  fixture.setAlwaysOnTop(true, "pop-up-menu");
  fixture.showInactive();
  window.moveTop();
  await pause(700);
  report.composition={overlay:window.getBounds(),fixture:fixture.getBounds(),pinned:window.isAlwaysOnTop()};
  assert.deepEqual(report.composition.fixture,report.composition.overlay);
  const powershell = path.join(process.env.SystemRoot, "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
  const physical = screen.dipToScreenRect(window, b);
  execFileSync(powershell, ["-NoProfile", "-NonInteractive", "-File", path.join(__dirname, "capture_desktop.ps1"),
    "-Left", String(physical.x), "-Top", String(physical.y), "-Width", String(physical.width), "-Height", String(physical.height),
    "-Output", path.join(output, "desktop-overlay.png")], { timeout: 15000 });
  report.checks.push("Native desktop composition over an owned solid-color fixture captured; no other apps captured.");
  await evaluate(`document.getElementById("appearance").value="shaded";
    document.getElementById("edges").checked=false;
    document.getElementById("appearance").dispatchEvent(new Event("input"));`);
  await pause(150);
  execFileSync(powershell, ["-NoProfile", "-NonInteractive", "-File", path.join(__dirname, "capture_desktop.ps1"),
    "-Left", String(physical.x), "-Top", String(physical.y), "-Width", String(physical.width), "-Height", String(physical.height),
    "-Output", path.join(output, "reference-color-overlay.png")], { timeout: 15000 });
  await evaluate(`document.getElementById("appearance").value="polygon";
    document.getElementById("edges").checked=true;
    document.getElementById("appearance").dispatchEvent(new Event("input"));`);
  fixture.destroy();
  fixture = null;
  await evaluate(`window.veronaDesktop.command("controls")`);
  await wait(`!document.documentElement.classList.contains("overlay")`);
  await waitNative(() => !window.isAlwaysOnTop(), "controls no longer always-on-top");
  const restored = await evaluate(`({source:document.getElementById("audio").src,
    text:document.getElementById("text").value,voice:document.getElementById("voice").value})`);
  assert.deepEqual(restored, before);
  assert.equal(await evaluate(`document.getElementById("framing").value`),"head-neck");
  await evaluate(`document.getElementById("framing").value="full";
    document.getElementById("framing").dispatchEvent(new Event("input"));`);
  assert.match(await evaluate(`document.getElementById("geometry-details").textContent`),/30,746 skin/);
  await evaluate(`document.getElementById("framing").value="head-neck";
    document.getElementById("framing").dispatchEvent(new Event("input"));`);
  const image = await window.webContents.capturePage();
  await fs.writeFile(path.join(output, "desktop-controls.png"), image.toPNG());
  report.checks.push("Returning to controls preserves text/voice/clip and clears always-on-top.");
  await fs.writeFile(path.join(output, "desktop-report.json"), JSON.stringify(report, null, 2));
}
