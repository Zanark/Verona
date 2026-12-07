import assert from "node:assert/strict";
import {HairPhysics, HAIR_SWAY_LIMIT} from "../verona/web/hair-physics.mjs";
import {rotationMatrix} from "../verona/web/orientation.mjs";
import {geometryBounds} from "../verona/web/native-viewport.mjs";
import {facialProfile} from "../verona/web/facial-features.mjs";
import {animePoint} from "../verona/web/anime-style.mjs";

const identity = rotationMatrix(0, 0, 0);
const run = (fps, short = false) => {
  const physics = new HairPhysics();
  let peak = 0;
  for (let frame = 0; frame <= fps*8; frame++) {
    const t = frame/fps;
    const yaw = t < 2 ? Math.sin(t*Math.PI)*.45 : 0;
    const offset = physics.sample(t*1000, rotationMatrix(.12*yaw, yaw, .3*yaw), true, short);
    for (let axis = 0; axis < 2; axis++) {
      assert(Number.isFinite(offset[axis]));
      assert(Math.abs(offset[axis]) <= HAIR_SWAY_LIMIT[axis]+1e-6);
    }
    peak = Math.max(peak, Math.hypot(...offset));
  }
  assert.deepEqual([...physics.offset], [0, 0]);
  assert.equal(physics.moving, false, "settled hair must release the shared RAF");
  return peak;
};
const peaks = [30, 60, 144].map(fps => run(fps));
assert(peaks.every(v => v > .15), "actual motion must drive a visible spring response");
assert(Math.max(...peaks)/Math.min(...peaks) < 1.15, "response must not depend on frame count");
assert(run(60, true) < peaks[1]*.4, "short cuts must remain substantially stiffer");
const physics = new HairPhysics(), buffer = physics.offset;
physics.sample(0, identity, true);
physics.sample(16, rotationMatrix(.2, .5, .2), true);
assert(physics.moving);
assert.equal(physics.sample(17, identity, false), buffer);
assert.deepEqual([...buffer], [0, 0]);
assert.equal(physics.moving, false);
physics.sample(20, identity, true);
physics.sample(36, rotationMatrix(.2, .5, .2), true);
assert(physics.moving);
physics.sample(1000, identity, true);
assert.deepEqual([...buffer], [0, 0], "resume must reset rather than integrate a hidden-time backlog");
physics.sample(900, identity, true);
assert.deepEqual([...buffer], [0, 0], "clock discontinuities must reset safely");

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
console.log("Hair springs settle, remain bounded across frame rates, reset safely and fit native/anime envelopes.");
