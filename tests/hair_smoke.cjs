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
    const r=hairQualification.renderer;r.gaze=[0,0];r.headAngles=[0,0];r.gazeMoving=false;
    document.documentElement.classList.add("overlay");
    Object.assign(c.style,{position:"fixed",left:"0",top:"0",width:"480px",height:"600px"});
    document.getElementById("follow-eyes").checked=false;
    document.getElementById("appearance").value="polygon";
  })()`);
  report.shader = await evaluate(`(async () => {
    const {HAIR_PHYSICS_GLSL,HAIR_SWAY_LIMIT}=await import("/hair-physics.mjs");
    const gl=document.createElement("canvas").getContext("webgl2");
    if(!gl)throw Error("Hair transform-feedback WebGL2 unavailable.");
    const shaders=[],buffers=[],program=gl.createProgram(),feedback=gl.createTransformFeedback();
    try {
      for(const [type,source] of [[gl.VERTEX_SHADER,\`#version 300 es
        precision highp float;
        layout(location=0) in vec3 point;
        out vec3 deformed,adjusted;
        \${HAIR_PHYSICS_GLSL}
        void main(){deformed=point;adjusted=normalize(vec3(.3,.4,.5));
          swayHair(deformed,adjusted,point,1.0);gl_Position=vec4(0,0,0,1);}\`],
        [gl.FRAGMENT_SHADER,"#version 300 es\\nprecision highp float;out vec4 color;void main(){color=vec4(1);}"]]) {
        const shader=gl.createShader(type);shaders.push(shader);gl.shaderSource(shader,source);gl.compileShader(shader);
        if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
        gl.attachShader(program,shader);
      }
      gl.transformFeedbackVaryings(program,["deformed","adjusted"],gl.INTERLEAVED_ATTRIBS);gl.linkProgram(program);
      if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
      gl.useProgram(program);gl.bindTransformFeedback(gl.TRANSFORM_FEEDBACK,feedback);
      const points=[];
      const gainWitness=points.push([0,129.5,-5.7])-1;
      for(const x of [-20,-8,0,8,20])for(const y of [120,130,140,150,155.5,160])
        for(const z of [-24,-8,0,8,16])points.push([x,y,z]);
      const normal=[.3,.4,.5].map(v=>v/Math.sqrt(.5));
      const tangent=[normal[2],0,-normal[0]],other=[
        normal[1]*tangent[2],normal[2]*tangent[0]-normal[0]*tangent[2],-normal[1]*tangent[0]];
      const witnesses=[];
      for(const p of [[-8,140,-8],[4,148,0],[20,145,16]]) {
        const start=points.length;points.push(p);
        for(const t of [tangent,other])for(const sign of [-1,1])points.push(p.map((v,a)=>v+sign*.01*t[a]));
        witnesses.push(start);
      }
      const input=gl.createBuffer(),output=gl.createBuffer();buffers.push(input,output);
      gl.bindBuffer(gl.ARRAY_BUFFER,input);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(points.flat()),gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,0);
      gl.bindBuffer(gl.TRANSFORM_FEEDBACK_BUFFER,output);gl.bufferData(gl.TRANSFORM_FEEDBACK_BUFFER,points.length*24,gl.STREAM_READ);
      gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER,0,output);gl.enable(gl.RASTERIZER_DISCARD);
      const uniform=name=>gl.getUniformLocation(program,name),data=new Float32Array(points.length*6);
      let normalError=0,checked=0,measuredGain=0;
      for(const rigid of [false,true])for(const sign of [-1,1]) {
        gl.uniform1i(uniform("hairFade"),rigid);
        gl.uniform2f(uniform("hairSway"),sign*.9,sign*.65);
        gl.uniform2f(uniform("hairTipSway"),sign*.9,sign*.65);
        gl.uniform1f(uniform("hairTwist"),sign*.045);
        gl.beginTransformFeedback(gl.POINTS);gl.drawArrays(gl.POINTS,0,points.length);gl.endTransformFeedback();
        gl.bindBuffer(gl.TRANSFORM_FEEDBACK_BUFFER,output);gl.getBufferSubData(gl.TRANSFORM_FEEDBACK_BUFFER,0,data);
        for(let i=0;i<points.length;i++) {
          const p=points[i],v=Array.from(data.subarray(i*6,i*6+3));
          if(v.some((x,a)=>!Number.isFinite(x)||Math.abs(x-p[a])>(a===1?.0001:HAIR_SWAY_LIMIT[a===0?0:1]+.0001)))
            throw Error("GPU hair exceeded its reserved envelope.");
          if((rigid||p[1]>=155.5)&&v.some((x,a)=>Math.abs(x-p[a])>.0001))throw Error("Hair roots/short style moved.");
          checked++;
        }
        if(!rigid) {
          measuredGain=data[gainWitness*6]/(sign*.9);
          if(Math.abs(measuredGain/1.5-2)>.0001 ||
            Math.abs(data[gainWitness*6+2]-(-5.7+sign*.65*1.5*2))>.0001)
            throw Error("Long-hair displacement must be twice the vr-130 field, not twice the original baseline.");
        }
        for(const i of witnesses)for(let t=0;t<2;t++) {
          const start=(i+1+t*2)*6,delta=[0,1,2].map(a=>data[start+6+a]-data[start+a]);
          const length=Math.hypot(...delta),n=Array.from(data.subarray(i*6+3,i*6+6));
          normalError=Math.max(normalError,Math.abs(delta.reduce((sum,v,a)=>sum+v*n[a],0))/length);
        }
      }
      if(normalError>.002||gl.getError()!==gl.NO_ERROR)throw Error("Hair inverse-transpose normal check failed.");
      return {points:checked,motionGain:measuredGain,relativeToVr130:measuredGain/1.5,
        rootAnchored:true,shortRigid:true,maxNormalTangentError:normalError};
    } finally {
      gl.disable(gl.RASTERIZER_DISCARD);gl.bindTransformFeedback(gl.TRANSFORM_FEEDBACK,null);
      for(const buffer of buffers)gl.deleteBuffer(buffer);
      gl.deleteTransformFeedback(feedback);gl.deleteProgram(program);for(const shader of shaders)gl.deleteShader(shader);
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    }
  })()`);
  report.checks.push("Actual shared GLSL keeps roots/short hair fixed, stays inside native reserves and corrects normals against finite-difference tangents.");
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
        r.hairPhysics.sample=()=>{r.hairPhysics.tipOffset.fill(0);r.hairPhysics.twist=0;return new Float32Array(2);};
        const before=pixels();
        const long=style==="claire"||style==="curls";
        // Stress the shader's rigid guard above; pixel comparisons use the actual short-style sampler.
        r.hairPhysics.sample=long
          ? ()=>{r.hairPhysics.tipOffset.set([.7,.4]);r.hairPhysics.twist=.035;return new Float32Array([.4,.2]);}
          : sample;
        const after=pixels();
        let changed=0,visible=0;
        const differences=[];
        for(let i=0;i<before.length;i+=4){if(after[i+3])visible++;
          if(before[i]!==after[i]||before[i+1]!==after[i+1]||before[i+2]!==after[i+2]||before[i+3]!==after[i+3]){
            changed++;
            if(differences.length<4)differences.push({pixel:i/4,before:[...before.subarray(i,i+4)],after:[...after.subarray(i,i+4)]});
          }}
        if(r.gl.getError()!==r.gl.NO_ERROR)throw Error("GL error in "+style+"/"+view);
        if(!long&&[...r.hairPhysics.offset,...r.hairPhysics.tipOffset,r.hairPhysics.twist].some(value=>value!==0))
          throw Error("The actual short-style sampler retained movement: "+style+"/"+view);
        if(Boolean(changed)!==long||!visible||r.activeHair!==buffers)
          throw Error("Long-only deformation or resource retention failed: "+JSON.stringify({style,view,changed,visible,
            differences,sameBuffers:r.activeHair===buffers,gaze:r.gaze,headAngles:r.headAngles,hairFade:Boolean(r.hairFade)}));
        results.push({style,view,changed,visible});
      }
    }
    r.hairPhysics.sample=sample;
    r.setHairStyle("claire");r.setPresentation("facemesh");r.setHairVisible(true);
    document.getElementById("appearance").value="polygon";
    return results;
  })()`);
  report.checks.push("Both long styles deform and both short styles remain pixel-identical in all four real views; hair buffers are retained and lit Surface compiles.");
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
      const state=await evaluate("hairQualification.state");
      assert(Math.abs(timing.peakSway-(enabled?Math.hypot(...state.gravity)*4/3:0))<1e-6,
        "Still hair must retain only its gravity-biased equilibrium.");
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
  const settled=await evaluate(`hairQualification.state`);
  assert(settled.offset.every((v,a)=>Math.abs(v-settled.gravity[a])<1e-6));
  assert(settled.tip.every((v,a)=>Math.abs(v-settled.gravity[a]*4/3)<1e-6));
  assert.equal(settled.twist,0);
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
  report.motion=[];
  for(const style of ["claire","curls"]) {
    await evaluate(`hairQualification.capture("${style}")`);
    try {
      for(let frame=0;frame<=300;frame++) {
        const state=await evaluate(`hairQualification.captureFrame(${frame})`);
        if([0,36,60,90,120,150,210,300].includes(frame)) {
          const file=`${style}-${String(frame).padStart(3,"0")}.png`;
          await fs.writeFile(path.join(output,file),(await window.webContents.capturePage()).toPNG());
          report.motion.push({style,frame,time:frame/60,...state,file});
        }
      }
    } finally { await evaluate("hairQualification.endCapture()"); }
  }
  report.checks.push("Both long styles render a deterministic turn/hold/reversal/stop sequence with representative captures; these are not human naturalness acceptance.");
  await fs.writeFile(path.join(output,"render.json"), JSON.stringify(report,null,2));
  window.destroy();
  app.exit(0);
}).catch(async error => {
  report.error=error.stack;
  await fs.writeFile(path.join(output,"render.json"),JSON.stringify(report,null,2));
  console.error(error.stack);
  app.exit(1);
});
