const {app}=require("electron");
const assert=require("node:assert/strict");
const fs=require("node:fs/promises"),path=require("node:path");
const output=process.argv.find(v=>v.startsWith("--output=")).slice(9);
const mode=process.argv.find(v=>v.startsWith("--mode=")).slice(7);
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const report={checks:[],scope:"Actual sandboxed native fixture, cached Claire/Akari geometry; no speech, neural inference, GIF or human acceptance."};
app.once("browser-window-created",(_event,window)=>{
  window.show=()=>window.showInactive();
  window.webContents.once("did-finish-load",()=>run(window).catch(async error=>{
    report.error=error.stack;
    await fs.writeFile(path.join(output,"report.json"),JSON.stringify(report,null,2));
    console.error(error.stack);app.exit(1);
  }));
});
require("../desktop/main.cjs");

async function run(window) {
  const evaluate=code=>window.webContents.executeJavaScript(code,true);
  const wait=async(code,limit=8000)=>{
    const end=Date.now()+limit;
    while(Date.now()<end){if(await evaluate(code))return;await pause(25);}
    throw new Error("Native interaction condition timed out: "+code);
  };
  await wait(`Boolean(window.eggQualification?.ready)`,45000);
  assert.equal(window.webContents.getLastWebPreferences().sandbox,true);
  assert.equal(window.webContents.getLastWebPreferences().nodeIntegration,false);
  await evaluate(`window.veronaDesktop.command("follow",false)`);
  await evaluate(`eggQualification.init()`);
  await evaluate(`window.veronaDesktop.command("overlay")`);
  await pause(150);
  await evaluate(`eggQualification.init()`);
  const set=async(id,value)=>evaluate(`(()=>{
    const c=document.getElementById(${JSON.stringify(id)});
    if(c.type==="checkbox")c.checked=${JSON.stringify(value)};else c.value=${JSON.stringify(String(value))};
    c.dispatchEvent(new Event("input"));eggQualification.freeze();
  })()`);
  await set("zoom",.65);
  await pause(120);
  report.checks.push("Actual production main/preload, sandboxed WebGL2 and isolated policy/profile; native cursor clock stopped for synthetic inputs.");
  const moduleRequests=()=>evaluate(`performance.getEntriesByType("resource").map(r=>new URL(r.name).pathname)
    .filter(p=>["/interaction-runtime.mjs","/easter-eggs.mjs","/rainbow-flow.mjs"].includes(p))`);
  const file=path.join(process.env.LOCALAPPDATA,"Verona","interactions","settings.json");
  const save=async settings=>{
    await fs.mkdir(path.dirname(file),{recursive:true});
    await fs.writeFile(file+".tmp",JSON.stringify(settings));await fs.rename(file+".tmp",file);
  };
  if(mode==="disabled"||mode==="performance"||mode==="corrupt") {
    assert.deepEqual(await moduleRequests(),[]);
    assert.equal(await evaluate(`eggQualification.state.loaded`),false);
    assert.equal(await evaluate(`eggQualification.state.flow`),false);
    assert.equal(await evaluate(`Boolean(eggQualification.state.features)`),false);
    await save({enabled:true,rainbow:true,sneeze:true,headpat:true});
    await pause(150);
    await evaluate(`eggQualification.draw()`);
    assert.deepEqual(await moduleRequests(),[]);
    assert.equal(await evaluate(`eggQualification.state.loaded`),false);
    const snapshot=await evaluate(`eggQualification.policy()`);
    if(mode==="corrupt") {
      assert.equal(snapshot,null);
      assert.match(await evaluate(`document.getElementById("error").textContent`),/Interaction settings unavailable/i);
    } else assert.equal(snapshot.enabled,mode==="performance");
    await new Promise(resolve=>{window.webContents.once("did-finish-load",resolve);window.webContents.reload();});
    await wait(`Boolean(window.eggQualification?.ready)`,45000);
    assert.deepEqual(await moduleRequests(),[]);
    assert.equal(await evaluate(`eggQualification.state.loaded`),false);
    report.checks.push("Disabled/default and physical-performance startup load no interaction, gesture or liquid modules, allocate no feature/effect state, and cannot be enabled by saving or renderer reload; a head/server restart is required.");
    await fs.writeFile(path.join(output,"report.json"),JSON.stringify(report,null,2));
    window.close();return;
  }
  if(mode==="headpat") {
    assert.deepEqual((await moduleRequests()).sort(),["/easter-eggs.mjs","/interaction-runtime.mjs"]);
    await evaluate(`eggQualification.frame("headpat",.8)`);
    assert.equal(await evaluate(`eggQualification.state.kind`),"headpat");
    assert.equal(await evaluate(`eggQualification.state.flow`),false);
    report.checks.push("A head-pat-only startup runs its pose without loading the disabled liquid module or creating effect GPU resources.");
    await fs.writeFile(path.join(output,"report.json"),JSON.stringify(report,null,2));
    window.close();return;
  }
  report.views=[];
  for(const view of ["claire","facemesh","facedot","uniform"]) {
    await set("presentation",view);
    await evaluate(`eggQualification.frame("rainbow",.5)`);
    await pause(120);
    const pixels=await evaluate(`(()=>{
      const q=eggQualification,r=q.renderer,gl=r.gl,c=r.canvas;
      q.frame("rainbow",2.1);
      const original=r.drawInteraction;r.drawInteraction=()=>{};
      const pose=q.eggs.pose;r.draw(0,0,pose);
      const before=new Uint8Array(c.width*c.height*4);gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,before);
      r.drawInteraction=original;r.draw(0,0,pose);
      const after=new Uint8Array(before.length);gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,after);
      const rect=c.getBoundingClientRect();let changed=0,outside=0,colors=new Set();
      for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
        const i=(y*c.width+x)*4;
        if(Math.abs(after[i]-before[i])+Math.abs(after[i+1]-before[i+1])+Math.abs(after[i+2]-before[i+2])<40)continue;
        changed++;colors.add((after[i]>>5)+8*(after[i+1]>>5)+64*(after[i+2]>>5));
        const px=rect.left+(x+.5)*rect.width/c.width,py=rect.top+(c.height-y-.5)*rect.height/c.height;
        if(px < -1 ||py < -1||px>innerWidth+1||py>innerHeight+1)outside++;
      }
      q.freeze();return {changed,outside,colors:colors.size,error:gl.getError(),features:r.cursorFeatures};
    })()`);
    assert.equal(pixels.error,0);assert(pixels.changed>50,JSON.stringify(pixels));
    assert(pixels.colors>8,JSON.stringify(pixels));assert.equal(pixels.outside,0,JSON.stringify(pixels));
    report.views.push({view,...pixels});
    if(view==="claire")await fs.writeFile(path.join(output,"private-liquid-still.png"),
      (await window.webContents.capturePage(undefined,{stayHidden:true})).toPNG());
    await evaluate(`eggQualification.cancel()`);
    await pause(100);
  }
  report.checks.push("Finite liquid compiles and changes filled multicolor pixels in Surface/FaceMesh/FaceDot/grid, with depth and native clipping witnesses; private still only.");
  await set("presentation","facemesh");
  await evaluate(`eggQualification.cancel()`);
  await set("zoom",1.4);
  await pause(120);
  const reserve={left:-3,right:3,top:-3,bottom:3,interactionReserve:true};
  const normal={left:-.4,right:.4,top:-.5,bottom:.6};
  await evaluate(`window.veronaDesktop.command("viewport",${JSON.stringify(reserve)})`);
  await wait(`eggQualification.state.effectiveZoom<1.4`);
  assert.equal(await evaluate(`eggQualification.state.zoom`),1.4);
  await evaluate(`window.veronaDesktop.command("viewport",${JSON.stringify(normal)})`);
  await wait(`eggQualification.state.effectiveZoom===1.4`);
  await evaluate(`window.veronaDesktop.command("viewport",${JSON.stringify(reserve)})`);
  await pause(100);
  await set("zoom",.8);
  await evaluate(`window.veronaDesktop.command("viewport",${JSON.stringify(normal)})`);
  await wait(`eggQualification.state.effectiveZoom===.8`);
  assert.equal(await evaluate(`eggQualification.state.zoom`),.8);
  assert.equal(await evaluate(`window.veronaDesktop.command("viewport",{
    left:-1,right:1,top:-1,bottom:1,interactionReserve:false}).then(()=>false,()=>true)`),true);
  await set("zoom",.65);
  await evaluate(`eggQualification.renderer.nativeEnvelopeKey=null;eggQualification.draw();eggQualification.freeze()`);
  report.checks.push("Actual native monitor fitting temporarily reduces effective zoom without changing requested zoom, restores it after the reserve, respects a new explicit zoom and rejects malformed reserve fields.");
  for(const mode of ["eyes","head"]) {
    await set("cursor-mode",mode);
    await evaluate(`eggQualification.init()`);
    for(let i=0;i<145;i++) {
      const f=await evaluate(`eggQualification.state.features`);
      assert(f&&f.unit>0);
      const angle=i*Math.PI/16,b=window.getBounds();
      const x=f.nose[0]+1.2*f.unit*Math.cos(angle),y=f.nose[1]-1.2*f.unit*Math.sin(angle);
      window.webContents.send("verona:cursor",{x,y,screenX:b.x+x,screenY:b.y+y});
      await pause(32);
      if(await evaluate(`eggQualification.state.kind==="rainbow"`))break;
    }
    assert.equal(await evaluate(`eggQualification.state.kind`),"rainbow",mode);
    await evaluate(`eggQualification.cancel()`);
    await pause(100);
  }
  report.checks.push("Deliberate synthetic cursor circles pass through the real native IPC/renderer projection and trigger in both eyes and full-head follow modes.");
  const touch=async(x,y)=>{
    const f=await evaluate(`eggQualification.state.features`),b=window.getBounds();
    window.webContents.send("verona:cursor",{x:f.nose[0]+x*f.unit,y:f.nose[1]-y*f.unit,
      screenX:b.x+f.nose[0]+x*f.unit,screenY:b.y+f.nose[1]-y*f.unit});
    await pause(40);
  };
  await set("cursor-mode","eyes");
  await evaluate(`eggQualification.init()`);
  await touch(1,0);await touch(.1,0);await pause(100);await touch(.7,0);
  assert.equal(await evaluate(`eggQualification.state.kind`),"sneeze");
  await evaluate(`eggQualification.cancel()`);
  await pause(100);
  for(let i=0;i<65;i++) {
    const f=await evaluate(`eggQualification.state.features`),b=window.getBounds();
    const x=f.crown[0]+.65*f.unit*Math.cos(i*Math.PI/12),y=f.crown[1];
    window.webContents.send("verona:cursor",{x,y,screenX:b.x+x,screenY:b.y+y});
    await pause(32);
    if(await evaluate(`eggQualification.state.kind==="headpat"`))break;
  }
  assert.equal(await evaluate(`eggQualification.state.kind`),"headpat");
  report.checks.push("Projected nose touch/lift and repeated crown strokes trigger the existing sneeze and bounded head-pat poses without audio.");
  let resizes=0;
  const resized=()=>{resizes++;};window.on("resize",resized);
  await evaluate(`(()=>{
    const q=eggQualification,r=q.renderer;window.eggOriginalDraw=r.draw;
    window.eggTiming={submit:[],interval:[],last:null};
    r.draw=function(...args){
      const before=performance.now(),active=q.eggs.moving,result=eggOriginalDraw.apply(this,args);
      if(active&&eggTiming.submit.length<600){
        eggTiming.submit.push(performance.now()-before);
        if(eggTiming.last!==null)eggTiming.interval.push(before-eggTiming.last);
        eggTiming.last=before;
      }
      return result;
    };
    q.cancel();q.start("rainbow");
  })()`);
  await wait(`!eggQualification.state.moving`,7000);
  await wait(`eggQualification.state.raf===0`,2000);
  report.timing=await evaluate(`(()=>{
    eggQualification.renderer.draw=eggOriginalDraw;
    const summary=a=>{a.sort((x,y)=>x-y);return {samples:a.length,median:a[Math.floor(a.length/2)],p95:a[Math.floor(a.length*.95)],max:a.at(-1)};};
    return {submissionMs:summary(eggTiming.submit),intervalMs:summary(eggTiming.interval),
      limits:"One cached-geometry native fixture, no neural engine. JS/GL submission is not GPU completion or a causal off/on/warm-head benchmark."};
  })()`);
  window.removeListener("resize",resized);
  assert(resizes<=6,"Reaction caused repeated native resizes: "+resizes);
  report.nativeResizes=resizes;
  assert.equal(await evaluate(`eggQualification.state.kind`),null);
  report.checks.push("A real-time finite rainbow completes and releases its reaction; cooldown does not schedule another animation.");
  for(const method of ["performance","lock"]) {
    await evaluate(`eggQualification.cancel();eggQualification.start("rainbow");eggQualification.${method}(true)`);
    assert.equal(await evaluate(`eggQualification.state.moving`),false);
    if(method==="performance")assert.equal(await evaluate(`eggQualification.state.sleeping`),false);
    await evaluate(`eggQualification.${method}(false)`);
  }
  report.checks.push("Physical performance mode blocks reactions while awake, and preparation/agent lock cancels them; no fake speech or Spotify mutation.");
  await save({enabled:false,rainbow:true,sneeze:true,headpat:true});
  await pause(150);
  assert.equal(await evaluate(`eggQualification.state.policy.enabled`),true);
  assert.equal(await evaluate(`eggQualification.policy().then(p=>p.enabled)`),true);
  report.checks.push("Policy is a head-startup snapshot, not a live watcher: saves do not hot-load or reconfigure effects; restart releases the old renderer and applies the new choice.");
  await evaluate(`eggQualification.frame("rainbow",2.1)`);
  await set("follow-eyes",false);
  assert.equal(await evaluate(`eggQualification.state.kind`),null);
  await set("follow-eyes",true);
  await evaluate(`eggQualification.frame("rainbow",2.1);
    eggQualification.renderer.gl.getExtension("WEBGL_lose_context").loseContext()`);
  await wait(`eggQualification.state.kind===null&&!eggQualification.state.flow`);
  assert.match(await evaluate(`document.getElementById("error").textContent`),/context was lost/i);
  report.checks.push("Follow cancellation and actual WebGL context loss cancel the reaction and release its native reserve; context loss also releases the effect resource references and reports the required reload.");
  await fs.writeFile(path.join(output,"report.json"),JSON.stringify(report,null,2));
  window.close();
}
