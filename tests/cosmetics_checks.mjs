import assert from "node:assert/strict";

export async function qualifyCosmetics(evaluate) {
  const result = await evaluate(`(async () => {
    const $=id=>document.getElementById(id),r=rendererFixture,g=r.gl,f=pixelFixture;
    const {BROW_PRESETS,BROW_FIELDS}=await import("/eyebrows.mjs");
    const saved=Object.fromEntries(["presentation","brow-preset","eye-glow-strength","eye-glow-opacity",
      "head-opacity",...BROW_FIELDS.map(field=>"brow-"+field.id)].map(id=>[id,$(id).value]));
    const colors=veronaAppearance.read(),hair=$("hair").checked;
    const images=[],presets=[],fields=[],glow=[],opacity=[];
    const hash=p=>{let h=2166136261;for(const byte of p)h=Math.imul(h^byte,16777619);return h>>>0;};
    const red=p=>{let count=0;for(let i=0;i<p.length;i+=4)
      if(p[i]>p[i+1]+40&&p[i]>p[i+2]+40&&p[i+3]>10)count++;return count;};
    for(const id of ["natural-blink","idle-life","follow-eyes"]){$(id).checked=false;$(id).dispatchEvent(new Event("input"));}
    $("hair").checked=false;$("hair").dispatchEvent(new Event("input"));
    veronaAppearance.apply({mesh:"#00FFFF",eyes:"#FF0000",hair:"#000000",lips:"#00FFFF",eyebrows:"#FF00FF"});
    let uploads=0,compiles=0,requests=0;
    const original={bufferData:g.bufferData,bufferSubData:g.bufferSubData,compileShader:g.compileShader,fetch:window.fetch};
    g.bufferData=function(...a){uploads++;return original.bufferData.apply(this,a);};
    g.bufferSubData=function(...a){uploads++;return original.bufferSubData.apply(this,a);};
    g.compileShader=function(...a){compiles++;return original.compileShader.apply(this,a);};
    window.fetch=(...a)=>{requests++;return original.fetch(...a);};
    try {
      for(const view of ["claire","facemesh","facedot","uniform"]) {
        f.change("presentation",view);
        f.change("brow-preset","original");const before=hash(f.pixels());
        const cost={uploads,compiles,requests};
        const samples=[];
        for(const preset of BROW_PRESETS.filter(style=>style.values)){
          f.change("brow-preset",preset.id);samples.push({id:preset.id,hash:hash(f.pixels())});
          if(view==="claire")images.push({name:"brows-"+preset.id,data:$("face").toDataURL("image/png")});
        }
        f.change("brow-preset","original");
        presets.push({view,before,restored:hash(f.pixels()),samples,
          uploads:uploads-cost.uploads,compiles:compiles-cost.compiles,requests:requests-cost.requests});
      }
      f.change("presentation","claire");
      for(const field of BROW_FIELDS) {
        f.change("brow-preset","natural");const before=f.pixels();
        f.change("brow-"+field.id,String(field.max));
        fields.push({id:field.id,changed:f.difference(before,f.pixels()),preset:$("brow-preset").value});
      }
      for(const view of ["claire","facemesh","facedot","uniform"]) {
        f.change("presentation",view);const samples=[];
        for(const strength of ["0","100","200"]){
          f.change("eye-glow-strength",strength);samples.push({strength,hash:hash(f.pixels())});
          images.push({name:"glow-"+view+"-"+strength,data:$("face").toDataURL("image/png")});
        }
        glow.push({view,samples});
      }
      f.change("presentation","facemesh");
      f.change("eye-glow-opacity","ignore");
      const layer=r.eyeOpacityLayer,textures=[...layer.textures],buffers=[...(layer.colorBuffers||[])];
      let opticalPixels=null;
      for(const percent of ["100","30","0"]){
        f.change("head-opacity",percent);
        const p=f.pixels();let eyeAlpha=0,eyeLight=0,eyes=0,faceAlpha=0,face=0;
        if(!opticalPixels)opticalPixels=Array.from({length:p.length/4},(_,n)=>n*4)
          .filter(i=>p[i]>220&&p[i+1]<10&&p[i+2]<10);
        for(let i=0;i<p.length;i+=4){
          if(p[i]<10&&p[i+1]>100&&p[i+2]>100){faceAlpha+=p[i+3];face++;}
        }
        for(const i of opticalPixels){eyeAlpha+=p[i+3];eyeLight+=p[i]*p[i+3]/255;eyes++;}
        opacity.push({percent,eyeAlpha:eyeAlpha/eyes,eyeLight:eyeLight/eyes,eyes,
          faceAlpha:face?faceAlpha/face:0,face,css:$("face").style.opacity});
        images.push({name:"independent-opacity-"+percent,data:$("face").toDataURL("image/png")});
      }
      const stable=textures.every((texture,i)=>texture===layer.textures[i]);
      r.draw(0,1);const closed=red(f.pixels());
      r.draw(0,0);const open=red(f.pixels());
      const w=$("face").width,h=$("face").height;
      layer.begin(w+1,h,true);layer.finish(.3);
      const resized=textures.every(texture=>!g.isTexture(texture))&&buffers.every(buffer=>!g.isRenderbuffer(buffer));
      r.draw(0);
      const resizedTextures=[...layer.textures],resizedBuffers=[...(layer.colorBuffers||[])];
      f.change("head-opacity","30");
      f.change("eye-glow-opacity","follow");
      const released=!layer.framebuffer&&!layer.textures&&!layer.resolveFramebuffer&&!layer.colorBuffers
        &&resizedTextures.every(texture=>!g.isTexture(texture))&&resizedBuffers.every(buffer=>!g.isRenderbuffer(buffer));
      const follows=$("face").style.opacity;
      const {attachSessionControls}=await import("/session-controls.mjs");
      const controls=attachSessionControls({agentControls:async()=>{},command:async()=>{}},error=>{throw error;});
      const described=controls.describe();
      const validation=[];
      for(const settings of [{"eye-glow-strength":"201"},{"eye-glow-strength":"-1"},
        {"eye-glow-opacity":"automatic"},{"brow-thickness":"2"},{"brow-preset":"missing"}]){
        let error="";try{await controls.apply(settings);}catch(e){error=e.message;}
        validation.push({settings,rejected:!!error});
      }
      await controls.apply({"brow-preset":"bold"});
      const presetThickness=$("brow-thickness").value;
      await controls.apply({"brow-thickness":".16","eye-glow-strength":"125","eye-glow-opacity":"ignore"});
      const custom={preset:$("brow-preset").value,thickness:$("brow-thickness").value,glow:$("eye-glow-strength").value};
      f.change("eye-glow-opacity","follow");
      f.change("eye-glow-strength","0");
      f.change("brow-preset","original");
      return {presets,fields,glow,opacity,stable,resized,released,closed,open,follows,validation,
        presetThickness,custom,described:described.filter(c=>c.id.startsWith("brow-")||c.id.startsWith("eye-glow")),
        images,samples:layer.samples,gl:g.getError()};
    } finally {
      g.bufferData=original.bufferData;g.bufferSubData=original.bufferSubData;
      g.compileShader=original.compileShader;window.fetch=original.fetch;
      for(const [id,value] of Object.entries(saved))if(id!=="brow-preset")f.change(id,value);
      f.change("brow-preset",saved["brow-preset"]);
      $("hair").checked=hair;$("hair").dispatchEvent(new Event("input"));
      veronaAppearance.apply(colors);
    }
  })()`);
  for (const row of result.presets) {
    assert.equal(row.before, row.restored, `${row.view}: Original must restore exact pixels.`);
    assert.equal(new Set(row.samples.map(sample=>sample.hash)).size, row.samples.length,
      `${row.view}: presets must produce different images.`);
    assert.equal(row.uploads, 0); assert.equal(row.compiles, 0); assert.equal(row.requests, 0);
  }
  for (const field of result.fields) {
    assert(field.changed>0, `${field.id}: a custom change must affect actual pixels.`);
    assert.equal(field.preset, "custom");
  }
  for (const row of result.glow) assert.equal(new Set(row.samples.map(sample=>sample.hash)).size, 3,
    `${row.view}: 0, 100 and 200 percent glow must render differently.`);
  assert(result.opacity.every(sample=>sample.eyes>5));
  assert(result.opacity.slice(0,2).every(sample=>sample.face>100));
  assert(Math.abs(result.opacity[0].eyeLight-result.opacity[1].eyeLight)<2, JSON.stringify(result.opacity));
  assert(Math.abs(result.opacity[0].eyeLight-result.opacity[2].eyeLight)<2, JSON.stringify(result.opacity));
  assert.equal(result.opacity[2].faceAlpha,0);
  assert(Math.abs(result.opacity[1].faceAlpha/result.opacity[0].faceAlpha-.3)<.03, JSON.stringify(result.opacity));
  assert(result.opacity.every(sample=>sample.css==="1"));
  assert(result.stable&&result.resized&&result.released);
  assert.equal(result.closed,0); assert(result.open>10);
  assert.equal(result.follows,"0.3");
  assert(result.validation.every(row=>row.rejected));
  assert.equal(result.presetThickness,"0.88");
  assert.deepEqual(result.custom,{preset:"custom",thickness:"0.16",glow:"125"});
  assert.equal(result.gl,0);
  return result;
}
