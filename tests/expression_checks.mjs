import assert from "node:assert/strict";

export async function qualifyExpressions(evaluate, metadata) {
  const result=await evaluate(`(async()=>{
    const r=rendererFixture,f=pixelFixture,$=id=>document.getElementById(id);
    const clips=await Promise.all(Object.entries(${JSON.stringify(metadata)}).map(async([name,meta])=>{
      const response=await fetch("/fixture-"+name,{cache:"no-store"});
      if(!response.ok)throw Error("Expression fixture transport failed.");
      const bytes=await response.arrayBuffer();
      if(bytes.byteLength!==meta.motionBytes)throw Error("Expression fixture motion is incomplete.");
      return {name,meta,bytes};
    }));
    for(const id of ["natural-blink","idle-life","follow-eyes"]){
      $(id).checked=false;$(id).dispatchEvent(new Event("input"));
    }
    f.change("presentation","facemesh");
    const images=[],comparisons={},rest=(()=>{r.clearClip();r.draw(0);return f.pixels();})();
    let neutral;
    for(const {name,meta,bytes} of clips){
      r.setClip(bytes,meta);r.draw(1.2);
      const visible=f.pixels();
      if(name==="neutral")neutral=visible;
      comparisons[name]={pixelsFromNeutral:f.difference(neutral,visible),
        cue:r.cheekinessExpression};
      images.push({name:"expression-"+name,data:$("face").toDataURL("image/png")});
      if(name==="cheekiness"){
        $("sideways-cheekiness").checked=false;r.draw(1.2);
        comparisons[name].disabledCuePixels=f.difference(visible,f.pixels());
        $("sideways-cheekiness").checked=true;r.draw(1.2);
        comparisons[name].restoredCuePixels=f.difference(visible,f.pixels());
      }
    }
    r.clearClip();r.draw(0);
    return {comparisons,clearedCue:r.cheekinessExpression,restoredPixels:f.difference(rest,f.pixels()),
      gl:r.gl.getError(),images,
      qualification:"Actual fixed-audio Claire neural clips, held at the same speech time in software WebGL. Muted; no semantic-expression or human acceptance."};
  })()`);
  assert.equal(result.comparisons.neutral.cue,0);
  assert.equal(result.comparisons.happy.cue,0);
  assert(result.comparisons.happy.pixelsFromNeutral>0,"Happy must visibly differ from same-audio neutral.");
  assert(result.comparisons.cheekiness.pixelsFromNeutral>0,"Cheekiness must visibly differ from neutral.");
  assert(result.comparisons.cheekiness.cue>0);
  assert(result.comparisons.cheekiness.disabledCuePixels>0,"The optional lip cue must be reversible.");
  assert.equal(result.comparisons.cheekiness.restoredCuePixels,0);
  assert.equal(result.clearedCue,0);
  assert.equal(result.restoredPixels,0,"Clearing speech must restore the original rest face.");
  assert.equal(result.gl,0);
  return result;
}
