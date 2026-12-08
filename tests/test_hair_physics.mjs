import assert from "node:assert/strict";
import {HairPhysics, HAIR_SWAY_LIMIT} from "../verona/web/hair-physics.mjs";
import {rotationMatrix} from "../verona/web/orientation.mjs";
import {geometryBounds} from "../verona/web/native-viewport.mjs";
import {facialProfile} from "../verona/web/facial-features.mjs";
import {animePoint} from "../verona/web/anime-style.mjs";

const identity = rotationMatrix(0, 0, 0);
const run = (fps, style = "claire") => {
  const physics = new HairPhysics();
  let peak = 0, lag = 0;
  for (let frame = 0; frame <= fps*8; frame++) {
    const t = frame/fps;
    const yaw = t < 2 ? Math.sin(t*Math.PI)*.45 : 0;
    const offset = physics.sample(t*1000, rotationMatrix(.12*yaw, yaw, .3*yaw), true, style);
    for (let axis = 0; axis < 2; axis++) {
      assert(Number.isFinite(offset[axis]));
      assert(Math.abs(offset[axis]) <= HAIR_SWAY_LIMIT[axis]+1e-6);
      assert(Number.isFinite(physics.tipOffset[axis]));
      assert(Math.abs(physics.tipOffset[axis]) <= HAIR_SWAY_LIMIT[axis]+1e-6);
    }
    peak = Math.max(peak, Math.hypot(...offset), Math.hypot(...physics.tipOffset), Math.abs(physics.twist)*12);
    lag = Math.max(lag, Math.hypot(...offset.map((v, i) => v-physics.tipOffset[i])));
  }
  assert.deepEqual([...physics.offset], [0, 0]);
  assert.deepEqual([...physics.tipOffset], [0, 0]);
  assert.equal(physics.twist, 0);
  assert.equal(physics.moving, false, "settled hair must release the shared RAF");
  return {peak, lag};
};
for (const style of ["claire", "curls"]) {
  const results = [30, 60, 144].map(fps => run(fps, style)), peaks = results.map(r => r.peak);
  assert(peaks.every(v => v > .15), "actual motion must drive a visible inertial response");
  assert(results.every(r => r.lag > .02), "ends must have their own lag, not translate as one wig");
  assert(Math.max(...peaks)/Math.min(...peaks) < 1.15, "response must not depend on frame count");
}
for (const style of ["curly-fade", "swept-quiff"]) assert.equal(run(60, style).peak, 0, "short styles must be rigid");
const physics = new HairPhysics(), buffer = physics.offset;
physics.sample(0, identity, true);
physics.sample(16, rotationMatrix(.2, .5, .2), true);
assert(physics.moving);
assert.equal(physics.sample(17, identity, false), buffer);
assert.deepEqual([...buffer], [0, 0]);
assert.equal(physics.moving, false);
assert.deepEqual([...physics.tipOffset], [0, 0]);
assert.equal(physics.twist, 0);
physics.sample(20, identity, true);
physics.sample(36, rotationMatrix(.2, .5, .2), true);
assert(physics.moving);
physics.sample(1000, identity, true);
assert(buffer.every(v => v === 0), "resume must reset rather than integrate a hidden-time backlog");
physics.sample(900, identity, true);
assert(buffer.every(v => v === 0), "clock discontinuities must reset safely");

const tilted = rotationMatrix(.3, 0, .4);
physics.reset();
physics.sample(0, identity, true);
for (let frame = 1; frame <= 480; frame++) physics.sample(frame*1000/60, tilted, true);
assert.equal(physics.moving, false, "gravity-biased rest must release RAF, not oscillate forever");
assert(Math.abs(physics.offset[0]+tilted[1]*.6) < 1e-6);
assert(Math.abs(physics.tipOffset[1]+tilted[7]*.6) < 1e-6);
assert(physics.offset.some(v => v !== 0), "held tilt must retain a small gravity bend");
physics.sample(8017, identity, true, "curly-fade");
assert.deepEqual([...physics.offset, ...physics.tipOffset, physics.twist], [0,0,0,0,0], "long-to-short must clear all state");
assert.equal(physics.moving, false);

for (const axis of [0, 1, 2]) {
  physics.reset();
  physics.sample(0, identity, true);
  const angles = [0,0,0]; angles[axis] = 1.2;
  physics.sample(16, rotationMatrix(...angles), true);
  assert(physics.moving, "a bounded sudden turn must still schedule settling");
  for (let frame = 2; frame <= 600; frame++) physics.sample(frame*16, identity, true);
  assert.equal(physics.moving, false);
  assert.deepEqual([...physics.offset, ...physics.tipOffset, physics.twist], [0,0,0,0,0]);
}

const meta = {quantization: 10000, scale: 12, center: [0, 146, 0]};
const skin = Int16Array.of(0, -9000, 0), hair = Int16Array.of(-4000, 8000, 3000, 4000, -2000, -4000);
for (const anime of [false, true]) {
  const bounds = geometryBounds(meta, facialProfile("claire"), skin, null, hair, null, null, anime, null, true);
  for (let n = 0; n < hair.length; n += 3) for (const x of [-1, 0, 1]) for (const z of [-1, 0, 1]) {
    let p = [0,1,2].map(a => hair[n+a]/meta.quantization*meta.scale+meta.center[a]);
    p[0] += x*HAIR_SWAY_LIMIT[0]; p[2] += z*HAIR_SWAY_LIMIT[1];
    if (anime) p = animePoint(p);
    assert(bounds.some(b => p.every((v, a) => v >= b[0][a]*meta.scale+meta.center[a]-1e-6
      && v <= b[1][a]*meta.scale+meta.center[a]+1e-6)), "native bounds must include maximum sway before anime warp");
  }
}
console.log("Long-only inertia, delayed tips, tilt rest, abrupt reversals, settling, resets and native/anime bounds pass.");
