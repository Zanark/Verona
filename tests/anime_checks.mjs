import assert from "node:assert/strict";

export async function qualifyAkari(evaluate, motion) {
  const result=await evaluate(`(async()=>{
    const r=rendererFixture,f=pixelFixture,$=id=>document.getElementById(id),g=r.gl,images=[];
    const {ANIME_GLSL,animePoint}=await import("/anime-style.mjs");
    const {CLAIRE_BLINK}=await import("/blinking.mjs");
    const metadata=${JSON.stringify(motion)};
    const [motionResponse,audioResponse]=await Promise.all([
      fetch("/fixture-motion",{cache:"no-store"}),fetch("/fixture-audio",{cache:"no-store"})]);
    if(!motionResponse.ok || !audioResponse.ok)throw Error("Akari fixture transport failed.");
    const bytes=await motionResponse.arrayBuffer(),audioBlob=await audioResponse.blob();
    if(bytes.byteLength!==metadata.motionBytes)throw Error("Akari fixture motion was incomplete.");
    const samples=[];
    for(let i=0;i<80;i++)samples.push([(i%8)*1.6-5.6,131+Math.floor(i/8)*2.5,(i%3)*4-3]);
    const shader=(type,source)=>{
      const s=g.createShader(type);g.shaderSource(s,source);g.compileShader(s);
      if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(s));
      return s;
    };
    const vertex=shader(g.VERTEX_SHADER,"#version 300 es\\nuniform vec3 blinkCenterA,blinkCenterB;"+
      ANIME_GLSL+"\\nin vec3 position;out vec3 mapped;void main(){mapped=animeWarp(position);gl_Position=vec4(0,0,0,1);}");
    const fragment=shader(g.FRAGMENT_SHADER,"#version 300 es\\nprecision highp float;out vec4 c;void main(){c=vec4(0);}");
    const program=g.createProgram();g.attachShader(program,vertex);g.attachShader(program,fragment);
    g.transformFeedbackVaryings(program,["mapped"],g.INTERLEAVED_ATTRIBS);g.linkProgram(program);
    if(!g.getProgramParameter(program,g.LINK_STATUS))throw Error(g.getProgramInfoLog(program));
    g.useProgram(program);
    for(const [i,name] of ["blinkCenterA","blinkCenterB"].entries())
      g.uniform3fv(g.getUniformLocation(program,name),CLAIRE_BLINK.centers[i]);
    const vao=g.createVertexArray();g.bindVertexArray(vao);
    const source=g.createBuffer(),target=g.createBuffer(),feedback=g.createTransformFeedback();
    g.bindBuffer(g.ARRAY_BUFFER,source);g.bufferData(g.ARRAY_BUFFER,new Float32Array(samples.flat()),g.STATIC_DRAW);
    const location=g.getAttribLocation(program,"position");g.enableVertexAttribArray(location);
    g.vertexAttribPointer(location,3,g.FLOAT,false,0,0);
    g.bindTransformFeedback(g.TRANSFORM_FEEDBACK,feedback);
    g.bindBufferBase(g.TRANSFORM_FEEDBACK_BUFFER,0,target);
    g.bufferData(g.TRANSFORM_FEEDBACK_BUFFER,samples.length*12,g.STREAM_READ);
    g.enable(g.RASTERIZER_DISCARD);g.beginTransformFeedback(g.POINTS);
    g.drawArrays(g.POINTS,0,samples.length);g.endTransformFeedback();g.disable(g.RASTERIZER_DISCARD);
    const mapped=new Float32Array(samples.length*3);g.getBufferSubData(g.TRANSFORM_FEEDBACK_BUFFER,0,mapped);
    const parity=Math.max(...samples.flatMap((p,i)=>animePoint(p).map((v,a)=>Math.abs(v-mapped[i*3+a]))));
    g.bindBufferBase(g.TRANSFORM_FEEDBACK_BUFFER,0,null);g.bindTransformFeedback(g.TRANSFORM_FEEDBACK,null);
    g.bindVertexArray(null);g.deleteVertexArray(vao);g.deleteTransformFeedback(feedback);
    g.deleteBuffer(source);g.deleteBuffer(target);g.deleteProgram(program);g.deleteShader(vertex);g.deleteShader(fragment);
    g.useProgram(r.program);
    for(const id of ["natural-blink","idle-life","follow-eyes"]){$(id).checked=false;$(id).dispatchEvent(new Event("input"));}
    f.change("presentation","claire");
    $("hair").checked=true;$("hair").dispatchEvent(new Event("input"));
    const capture=name=>{r.draw(0);images.push({name,data:$("face").toDataURL("image/png")});};
    capture("akari-rest");
    const original=f.pixels(),colors={};
    r.gaze=[.3,.1];r.draw(0);const gaze=f.difference(original,f.pixels());r.gaze=[0,0];r.draw(0);
    for(const key of ["mesh","eyes","hair","lips","eyebrows"]){
      veronaAppearance.apply({[key]:"#00FF00"});r.draw(0);
      colors[key]=f.difference(original,f.pixels());veronaAppearance.apply({[key]:null});
    }
    r.setClip(bytes,metadata);r.draw(.5);const moving=f.difference(original,f.pixels());
    images.push({name:"akari-speech",data:$("face").toDataURL("image/png")});
    r.draw(.5,1);images.push({name:"akari-blink",data:$("face").toDataURL("image/png")});
    const audio=new Audio(URL.createObjectURL(audioBlob));
    const clock={frames:0,maximumTime:0,ended:false};
    await audio.play();
    await new Promise((resolve,reject)=>{
      audio.addEventListener("ended",()=>{clock.ended=true;resolve();},{once:true});
      audio.addEventListener("error",()=>reject(Error("Fixed Akari qualification audio failed.")),{once:true});
      const tick=()=>{if(audio.ended)return;r.draw(audio.currentTime);
        clock.frames++;clock.maximumTime=Math.max(clock.maximumTime,audio.currentTime);requestAnimationFrame(tick);};
      tick();
    });
    URL.revokeObjectURL(audio.src);
    r.clearClip();
    const costs=[];
    for(let cycle=0;cycle<3;cycle++)for(const style of ["curls","curly-fade","swept-quiff","claire"]){
      f.change("hairstyle",style);r.draw(0);costs.push({cycle,style,...resourceProbe(),gl:g.getError()});
    }
    f.change("framing","head-neck");f.change("neck-depth","0");capture("akari-crop");
    f.change("framing","full");f.change("yaw",".4363");capture("akari-turn");f.change("yaw","0");
    f.change("brow-preset","bold");capture("akari-brows");f.change("brow-preset","original");
    f.change("eye-glow-strength","200");f.change("eye-glow-opacity","ignore");
    f.change("head-opacity","0");capture("akari-independent-eyes");
    const glow={offscreen:!!r.eyeOpacityLayer.framebuffer,gl:g.getError()};
    f.change("head-opacity","100");f.change("eye-glow-opacity","follow");
    f.change("eye-glow-strength","0");
    return {colors,moving,costs,glow,images,parity,clock,gaze,title:document.title,
      originalHair:[...$("hairstyle").options].find(o=>o.value==="claire").textContent,
      qualification:"Actual authored Akari mesh and complete neural speech poses in isolated software WebGL. No human acceptance."};
  })()`);
  assert.equal(result.title,"Verona | fixture | akari");
  assert(result.parity<.00005,`GPU sculpt differs from the authored map: ${result.parity} cm.`);
  assert(result.clock.ended && result.clock.frames>1 && result.clock.maximumTime>0,
    `Audio-clocked draws must advance through playback: ${JSON.stringify(result.clock)}`);
  assert(result.gaze>0,"Akari's authored optics must follow procedural gaze.");
  assert.match(result.originalHair,/Akari layered bob/);
  for(const [key,count] of Object.entries(result.colors))assert(count>0,`${key} must visibly change Akari.`);
  assert(result.moving>100,"Actual speech must visibly move Akari.");
  assert(result.glow.offscreen && result.glow.gl===0);
  for(const cost of result.costs) {
    const first=result.costs.find(c=>c.style===cost.style);
    assert.equal(cost.bytes,first.bytes,`${cost.style} accumulates GPU resources.`);
    assert.equal(cost.gl,0);
  }
  return result;
}
