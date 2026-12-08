import assert from "node:assert/strict";
import test from "node:test";
import {EasterEggs,EGG_DEFAULTS,EGG_DURATION,featureAnchors,projectFeature} from "../verona/web/easter-eggs.mjs";
import {FLOW,FLOW_RESERVE,liquidPoint} from "../verona/web/rainbow-flow.mjs";
import {rotationMatrix} from "../verona/web/orientation.mjs";
const crown={x:0,y:2.5};
const enabled={...EGG_DEFAULTS,enabled:true};
const ready=()=>{const e=new EasterEggs();e.configure(enabled);return e;};
function circles(e,start=0,direction=1) {
  for(let i=0;i<150&&!e.moving;i++) {
    const a=direction*i*Math.PI/16;e.input(1.2*Math.cos(a),1.2*Math.sin(a),crown,start+i*32);
  }
}

test("four deliberate circles in either direction, not jitter, reversal or a stale path",()=>{
  for(const direction of [-1,1]){const e=ready();circles(e,0,direction);assert.equal(e.kind,"rainbow");}
  const noise=ready(),reversal=ready(),stale=ready();
  for(let i=0;i<400;i++) {
    noise.input(.05*Math.sin(i),.05*Math.cos(i),crown,i*32);
    const a=Math.sin(i/8)*2;reversal.input(Math.cos(a),Math.sin(a),crown,i*32);
    stale.input(Math.cos(i*.5),Math.sin(i*.5),crown,i*900);
  }
  for(const e of [noise,reversal,stale])assert.equal(e.moving,false);
});
test("a brief nose touch and lift sneezes; a quick crossing or long hover does not",()=>{
  const e=ready();e.input(1,0,crown,0);e.input(.25,0,crown,32);
  e.input(.1,0,crown,64);e.input(.5,0,crown,264);assert.equal(e.kind,"sneeze");
  for(const delay of [32,700,1200]) {
    const p=ready();p.input(1,0,crown,0);p.input(.1,0,crown,32);
    p.input(.6,0,crown,32+delay);assert.equal(p.moving,false);
  }
});
test("several crown strokes react; elsewhere or a single pass does not",()=>{
  for(const y of [2.5,1.2]) {
    const e=ready();
    for(let i=0;i<70&&!e.moving;i++)e.input(.65*Math.cos(i*Math.PI/12),y,crown,i*32);
    assert.equal(e.kind,y===2.5?"headpat":null);
  }
  const e=ready();for(let i=0;i<20;i++)e.input(-.8+i*.08,2.5,crown,i*32);
  assert.equal(e.moving,false);
});
test("individual/master disables, finite release, cooldown and interrupted scheduling",()=>{
  for(const kind of Object.keys(EGG_DURATION)) {
    const e=ready();e.configure({...enabled,[kind]:false});
    assert.equal(e.trigger(kind,0),false);
    e.configure(enabled);assert.equal(e.trigger(kind,0),true);
    for(let t=0;t<EGG_DURATION[kind];t+=16) {
      const p=e.sample(t);
      assert.equal(p.moving,true);
      for(const value of Object.values(p))if(typeof value==="number")assert.ok(Number.isFinite(value));
      assert.ok(p.pitch>=-.101&&p.pitch<=.261&&Math.abs(p.yaw)<=.14&&Math.abs(p.roll)<=.12);
    }
    assert.equal(e.sample(EGG_DURATION[kind]),null);assert.equal(e.moving,false);
    assert.equal(e.trigger(kind,EGG_DURATION[kind]+100),false);
    assert.equal(e.trigger(kind,EGG_DURATION[kind]+12001),true);
    assert.equal(e.sample(EGG_DURATION[kind]+12017,false),null);
    assert.equal(e.moving,false);
  }
  const e=ready();e.trigger("rainbow",0);assert.equal(e.sample(500),null);
  e.configure({...EGG_DEFAULTS,enabled:false});circles(e,30000);assert.equal(e.moving,false);
  assert.throws(()=>e.configure({...EGG_DEFAULTS,sneeze:1}));
});
test("ballistic paths stay in the reserved extent, with downward acceleration",()=>{
  const a=liquidPoint([0,0,0],[0,0,0],.2),b=liquidPoint([0,0,0],[0,0,0],.4);
  assert.ok(Math.abs(b[1]/a[1]-4)<1e-10);
  for(let angle=0;angle<7;angle+=.1)for(let tilt=-1.5;tilt<1.6;tilt+=.2)
    for(let t=0;t<=FLOW.life;t+=.01) {
      const v=[14*Math.cos(tilt)*Math.sin(angle),14*Math.sin(tilt),14*Math.cos(tilt)*Math.cos(angle)];
      const p=liquidPoint([0,0,0],v,t);
      assert.ok(Math.abs(p[0])+1.3<FLOW_RESERVE.side);
      assert.ok(p[1]+1.3<FLOW_RESERVE.top&&-p[1]+1.3<FLOW_RESERVE.bottom);
    }
});
test("bounded feature anchors use actual rest/hair data and the renderer transform",()=>{
  const meta={quantization:100,scale:10,center:[0,140,0]},profile={mouth:[0,140,2],depth:[4,3]};
  const data=Int16Array.from([0,42,70,0,150,0,0,-200,0]),hair=Int16Array.from([0,190,0]);
  const anchors=featureAnchors(data,meta,profile,undefined,hair);
  assert.deepEqual(anchors,{nose:[0,144.2,7],crown:[0,159,0]});
  const p=projectFeature(anchors.nose,meta,{center:[0,.2,0]},.8,
    {rotation:rotationMatrix(0,0,0),offset:[.1,.2,.3]});
  assert.ok(Math.abs(p[0]-.1)<1e-10&&Math.abs(p[1]-.376)<1e-6&&Math.abs(p[2]-.86)<1e-6);
});
