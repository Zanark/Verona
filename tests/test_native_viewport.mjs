import assert from "node:assert/strict";
import {motionExtrema, geometryBounds, movementEnvelope} from "../verona/web/native-viewport.mjs";
import {rotationMatrix, trackedHeadPose, cursorGaze, cursorHeadAngles} from "../verona/web/orientation.mjs";
import {facialProfile} from "../verona/web/facial-features.mjs";
import {animePoint} from "../verona/web/anime-style.mjs";

const neutral = Int16Array.from([-1000, -2000, 100, 1000, 2000, 200]);
const positions = Int16Array.from([...neutral, -1300, -2600, 150, 1500, 2200, 350]);
const motion = motionExtrema(positions, neutral);
assert.deepEqual([...motion.minimum], [-1300, -2600, 100, 1000, 2000, 200]);
assert.deepEqual([...motion.maximum], [-1000, -2000, 150, 1500, 2200, 350]);
assert.equal(motion.minimum.byteLength+motion.maximum.byteLength, neutral.byteLength*2);
assert.throws(() => motionExtrema(positions.subarray(1), neutral));
const meta = {quantization: 10000, scale: 12, center: [0, 146, 0]};
const fit = {center: [0, 0, 0], scale: 1.1};
const box = [[-.65, -.9, -.6], [.72, .9, .55]];
const transform = (m, p) => [0, 1, 2].map(a => m[a]*p[0]+m[a+3]*p[1]+m[a+6]*p[2]);
let checked = 0;
for (const tracking of [false, true]) for (const angles of [[0,0,0], [.8,-1.2,.7], [-2,1.8,-1.5]]) {
  const manual = rotationMatrix(...angles), envelope = movementEnvelope([box], meta, fit, manual, tracking);
  for (let i = 0; i <= 8; i++) for (let j = 0; j <= 8; j++) for (let k = 0; k <= 4; k++) {
    const pitch = tracking ? -.55+1.26*i/8 : -.1+.36*i/8;
    const yaw = (tracking ? .79 : .14)*(j/4-1), roll = -.12+.24*k/4;
    const center = meta.center.map((v, a) => v+fit.center[a]*meta.scale);
    const pose = trackedHeadPose([pitch, yaw], manual, center, meta.scale/(fit.scale*.9), roll);
    for (let corner = 0; corner < 8; corner++) {
      const p = transform(pose.rotation, [0, 1, 2].map(a => (box[(corner >> a)&1][a]-fit.center[a])*fit.scale*.9))
        .map((v, a) => v+pose.offset[a]);
      assert(p[0] >= envelope.left-1e-6 && p[0] <= envelope.right+1e-6);
      assert(-p[1] >= envelope.top-1e-6 && -p[1] <= envelope.bottom+1e-6);
      checked++;
    }
  }
}
const rest = Int16Array.from([-6000,-8500,3000, 6000,8000,4000, 0,-4000,5000]);
const profile = facialProfile("claire");
for (const anime of [false, true]) {
  const bounds = geometryBounds(meta, profile, rest, null, null, null, null, anime);
  for (let i=0; i<rest.length; i+=3) {
    const world = [0,1,2].map(a => rest[i+a]/meta.quantization*meta.scale+meta.center[a]);
    const point = anime ? animePoint(world) : world;
    assert(bounds.some(box => [0,1,2].every(a => point[a] >= box[0][a]*meta.scale+meta.center[a]
      && point[a] <= box[1][a]*meta.scale+meta.center[a])));
  }
}
const original = {left:0, top:0, width:480, height:600};
const cropped = {left:-119, top:-80, width:480, height:600};
const rotation = rotationMatrix(.2, -.3, .1);
for (const project of [cursorGaze, cursorHeadAngles]) {
  assert.deepEqual(project(200, 300, original, rotation, 1, meta.center, meta.scale),
    project(81, 220, cropped, rotation, 1, meta.center, meta.scale));
}
console.log(`Native envelopes contain ${checked} rotated movement witnesses; packed motion, anime and cropped cursor projection pass.`);
