const {app, BrowserWindow} = require("electron");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const flag = name => process.argv.find(v => v.startsWith(`--${name}=`)).slice(name.length+3);
const output = flag("output"), seconds = Number(flag("seconds"));
app.setPath("userData", flag("user-data-dir"));
app.setPath("sessionData", flag("user-data-dir"));
for (const name of ["disable-background-networking", "disable-component-update", "disable-sync"]) app.commandLine.appendSwitch(name);
app.commandLine.appendSwitch("host-resolver-rules", "MAP * ~NOTFOUND, EXCLUDE 127.0.0.1");
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const report = {checks: [], phases: []};
let window;
app.whenReady().then(async () => {
  window = new BrowserWindow({width:480,height:600,useContentSize:true,show:false,focusable:false,
    transparent:true,webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false,backgroundThrottling:false}});
  await window.loadURL(process.env.VERONA_LOCAL_URL);
  window.showInactive();
  const evaluate = async source => {
    const result = await window.webContents.executeJavaScript(`(async()=>{
      try{return await (${source});}catch(error){return {qualificationError:error.stack};}
    })()`, true);
    if(result?.qualificationError)throw Error(result.qualificationError);
    return result;
  };
  for (let n=0; ; n++) {
    if (await evaluate(`Boolean(window.hairQualification && !document.getElementById("generate").disabled)`)) break;
    if(n>1200)throw Error("Warm head renderer did not become ready.");
    await pause(50);
  }
  assert.equal(window.webContents.getLastWebPreferences().sandbox, true);
  await evaluate(`(() => {
    hairQualification.freeze();const c=document.getElementById("face");
    document.documentElement.classList.add("overlay");
    Object.assign(c.style,{position:"fixed",left:"0",top:"0",width:"480px",height:"600px"});
    document.getElementById("follow-eyes").checked=false;
    document.getElementById("appearance").value="polygon";
  })()`);
  report.views = await evaluate(`(() => {
    const r=hairQualification.renderer, results=[];
    const sample=r.hairPhysics.sample;
    const pixels=()=>{r.draw(0);const data=new Uint8Array(r.canvas.width*r.canvas.height*4);
      r.gl.readPixels(0,0,r.canvas.width,r.canvas.height,r.gl.RGBA,r.gl.UNSIGNED_BYTE,data);return data;};
    for(const style of ["claire","curls","curly-fade","swept-quiff"]) {
      r.setHairStyle(style);
      for(const view of ["claire","facemesh","facedot","uniform"]) {
        r.setPresentation(view);r.setHairVisible(true);
        if(view==="claire")document.getElementById("appearance").value="shaded";
        const buffers=r.activeHair;
        r.hairPhysics.sample=()=>new Float32Array(2);
        const before=pixels();
        r.hairPhysics.sample=()=>new Float32Array([.4,.2]);
        const after=pixels();
        let changed=0,visible=0;
        for(let i=0;i<before.length;i+=4){if(after[i+3])visible++;
          if(before[i]!==after[i]||before[i+1]!==after[i+1]||before[i+2]!==after[i+2]||before[i+3]!==after[i+3])changed++;}
        if(r.gl.getError()!==r.gl.NO_ERROR)throw Error("GL error in "+style+"/"+view);
        if(!changed||!visible||r.activeHair!==buffers)throw Error("Hair deformation or resource retention failed in "+style+"/"+view);
        results.push({style,view,changed,visible});
      }
    }
    r.hairPhysics.sample=sample;
    r.setHairStyle("claire");r.setPresentation("facemesh");r.setHairVisible(true);
    document.getElementById("appearance").value="polygon";
    return results;
  })()`);
  report.checks.push("All four hairstyles and four real views deform visible pixels without replacing hair buffers; lit Surface compiles.");
  const phases = [
    [0,false,false],[1,true,false],[2,true,true],[3,false,true],
    [4,false,true],[5,true,true],[6,true,false],[7,false,false]];
  for (const [index, enabled, movement] of seconds ? phases : []) {
    const id = String(index);
    await fs.writeFile(path.join(output,"phase.json"), JSON.stringify({id,measuring:false}));
    await evaluate(`hairQualification.start(${enabled},${movement})`);
    await pause(3000);
    await evaluate(`(()=>{hairQualification.finish();hairQualification.start(${enabled},${movement})})()`);
    await fs.writeFile(path.join(output,"phase.json"), JSON.stringify({id,measuring:true}));
    await pause(seconds*1000);
    const stats = await evaluate(`hairQualification.finish()`);
    await fs.writeFile(path.join(output,"phase.json"), JSON.stringify({id,measuring:false}));
    const quantile = (values, q) => values.length ? [...values].sort((a,b)=>a-b)[Math.min(values.length-1,Math.floor(values.length*q))] : null;
    const timing = {frames:stats.frames,submitP50:quantile(stats.submit,.5),submitP95:quantile(stats.submit,.95),
      intervalP50:quantile(stats.intervals,.5),intervalP95:quantile(stats.intervals,.95),peakSway:stats.peakSway};
    if (movement) assert(timing.frames>seconds*20);
    if (movement && enabled) assert(timing.peakSway>.1);
    if (!movement) {
      assert.equal(stats.queuedRAF,0,"Settled idle must release the shared RAF.");
      assert.equal(stats.settling,false);
      assert.equal(timing.peakSway,0);
    }
    if (!enabled) assert.equal(timing.peakSway,0);
    report.phases.push({id,enabled,movement,timing});
  }
  if(seconds)report.checks.push("Matched ABBA physics off/on phases complete; disabled/settled hair retains no idle RAF.");
  await evaluate(`hairQualification.start(true,true)`);
  await pause(600);
  assert((await evaluate(`hairQualification.state`)).moving);
  await evaluate(`hairQualification.stopMotion()`);
  for(let n=0;;n++) {
    const state=await evaluate(`hairQualification.state`);
    if(!state.moving&&!state.raf)break;
    if(n>40)throw Error("Actual shared RAF did not settle after head motion stopped.");
    await pause(100);
  }
  assert.deepEqual((await evaluate(`hairQualification.state`)).offset,[0,0]);
  await evaluate(`(()=>{hairQualification.finish();hairQualification.start(true,true);})()`);
  await pause(300);
  assert((await evaluate(`hairQualification.state`)).moving);
  await evaluate(`(()=>{const input=document.getElementById("hair-physics");input.checked=false;
    input.dispatchEvent(new Event("input"));hairQualification.stopMotion();})()`);
  await pause(100);
  const disabled=await evaluate(`hairQualification.state`);
  assert.deepEqual(disabled.offset,[0,0]);
  assert.equal(disabled.moving,false);
  assert.equal(disabled.raf,0);
  await evaluate(`hairQualification.finish()`);
  report.checks.push("Actual production spring/RAF settles after a head turn and the live checkbox restores static hair immediately.");
  await fs.writeFile(path.join(output,"render.json"), JSON.stringify(report,null,2));
  window.destroy();
  app.exit(0);
}).catch(async error => {
  report.error=error.stack;
  await fs.writeFile(path.join(output,"render.json"),JSON.stringify(report,null,2));
  console.error(error.stack);
  app.exit(1);
});
