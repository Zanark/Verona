import {CLAIRE_BLINK} from "./blinking.mjs";
import {HAIR_SWAY_LIMIT} from "./hair-physics.mjs";

const axes = [0, 1, 2];
const empty = () => [[Infinity, Infinity, Infinity], [-Infinity, -Infinity, -Infinity]];
const include = (box, point) => {
  for (const a of axes) {
    box[0][a] = Math.min(box[0][a], point[a]);
    box[1][a] = Math.max(box[1][a], point[a]);
  }
};
const corners = box => Array.from({length: 8}, (_, i) => axes.map(a => box[(i >> a) & 1][a]));
const transform = (m, p) => axes.map(a => m[a]*p[0] + m[a+3]*p[1] + m[a+6]*p[2]);
const add = (a, b) => [a[0]+b[0], a[1]+b[1]];
const neg = a => [-a[1], -a[0]];
const mul = (a, b) => {
  const p = [a[0]*b[0], a[0]*b[1], a[1]*b[0], a[1]*b[1]];
  return [Math.min(...p), Math.max(...p)];
};
function trig(range, cosine = false) {
  const [a, b] = range.map(v => v + (cosine ? Math.PI/2 : 0));
  const values = [Math.sin(a), Math.sin(b)];
  for (let k = Math.ceil((a-Math.PI/2)/Math.PI); Math.PI/2+k*Math.PI <= b; k++) {
    values.push(k % 2 ? -1 : 1);
  }
  return [Math.min(...values), Math.max(...values)];
}

export function motionExtrema(positions, neutral) {
  if (!neutral.length || positions.length % neutral.length) throw Error("Invalid native motion envelope.");
  const minimum = neutral.slice(), maximum = neutral.slice();
  for (let start = 0; start < positions.length; start += neutral.length) {
    for (let i = 0; i < neutral.length; i++) {
      const value = positions[start+i];
      if (value < minimum[i]) minimum[i] = value;
      if (value > maximum[i]) maximum[i] = value;
    }
  }
  return {minimum, maximum};
}

function cosmeticBounds(rest, profile, rig, gain) {
  const smooth = (a, b, v) => {
    const t = Math.max(0, Math.min(1, (v-a)/(b-a)));
    return t*t*(3-2*t);
  };
  const field = (x, y, rx, ry) => 1-smooth(.35, 1, Math.hypot(x/rx, y/ry));
  const eye = rig.centers.reduce((a, b) => Math.abs(rest[0]-a[0]) < Math.abs(rest[0]-b[0]) ? a : b);
  const local = rest.map((v, a) => (v-eye[a])/rig.radius[a]);
  const lid = (1-smooth(1.05, 1.9, Math.hypot(local[0], local[1])))*smooth(.15, .65, local[2]);
  const mouthY = profile.mouth[1], mouthZ = profile.depth[0]+.25;
  const py = rest[1]+(147.52-rest[1])*(140.15-mouthY)/(147.52-mouthY);
  const pz = rest[2]+(1-smooth(mouthY+2, mouthY+5, rest[1]))*(3.8-mouthZ);
  const x = rest[0]-.08, y = py-140.15, sign = Math.sign(x), front = smooth(.6, 2.6, pz);
  const corner = field(Math.abs(x)-2, y, 2, 1.8);
  const lip = field(x, y, 3.2, 1.1), cheek = field(Math.abs(x)-4, y-2.6, 2.5, 2.5);
  const brow = field(rest[0]-eye[0], rest[1]-eye[1]-1.8, 2, 1.2);
  const inner = 1-smooth(1, 4, Math.abs(x)), nose = field(x, y-3.8, 2.2, 2.1);
  const jaw = (1-smooth(-.5, .6, y))*(1-smooth(3, 6, Math.abs(x)));
  const t = Math.min(1, Math.abs(rest[0]-profile.mouth[0])/(profile.mouth[2]-.3));
  const lipSide = rest[1]-(mouthY*(1-t*t)+profile.upper[4]*t*t);
  const core = 1-smooth(2.8, 4, Math.abs(x));
  const lower = (1-core)*(1-smooth(-.10, .10, y))*(1-smooth(2.8, 6, Math.abs(x)))
    + core*(lipSide < 0 ? 1 : 0);
  const opening = Math.sqrt(Math.max(0, 1-(x/2.2)**2)), band = 1-smooth(.8, 2.4, Math.abs(y));
  const yawn = .5*lip*smooth(0, .08, lipSide)-3.4*lower*(.55*(1-band)+opening*band);
  const pull = smooth(-3.1, 2.4, x)*(1-smooth(3, 5.6, x))
    *(1-smooth(.9, 2.9, Math.abs(y)))*smooth(1, 3.8, pz)*gain;
  const result = [[0, 0, 0], [0, 0, 0]];
  const term = (axis, value) => {
    result[0][axis] += Math.min(0, value); result[1][axis] += Math.max(0, value);
  };
  for (const value of [sign*.62*corner, -sign*.22*brow*inner, -x*.22*lip,
    sign*.4*cheek, -.45*jaw, .45*jaw]) term(0, value*front);
  for (const value of [1.4*corner, .75*brow, -.4*brow*inner, .42*nose,
    -y*.65*lip, -jaw, .18*cheek, yawn]) term(1, value*front);
  term(2, (lip*.6+cheek*.45)*front); term(2, -.5*lower*front);
  term(0, 1.65*pull); term(1, 1.05*pull);
  term(1, -local[1]*rig.radius[1]*lid);
  term(2, Math.max(0, 1.04-local[2])*rig.radius[2]*lid);
  const radius = Math.hypot(local[0], local[1]);
  term(2, radius >= .7 && radius <= 1.7 && local[2] >= .15 ? .16 : 0);
  return result;
}

// Bound the complete-pose warp, including interior Gaussian extrema, not just its corners.
function animeBounds(box) {
  const [low, high] = box, result = empty(), cx = .08;
  const x = mul([low[0]-cx, high[0]-cx], [.725, 1]);
  const lip = .1*3.1*Math.pow(1/6, 1/6)*Math.exp(-1/6);
  const orbitalX = 2*.22*2.15*Math.pow(.25, .25)*Math.exp(-.25);
  const orbitalY = 2*(.56*2.2/Math.sqrt(2*Math.E)
    + .1*(2.15*Math.pow(.25, .25)*Math.exp(-.25)+.1));
  include(result, [cx+x[0]-orbitalX-lip, low[1]-orbitalY, low[2]-1.05]);
  include(result, [cx+x[1]+orbitalX+lip,
    high[1]+Math.max(.115*Math.max(0, 148-low[1]), .035*Math.max(0, high[1]-148))+orbitalY,
    high[2]+.35]);
  return result;
}

export function geometryBounds(meta, profile, skin, vertices, hair, hairVertices, motion, anime = false, eyes = null, physics = false) {
  const boxes = Array.from({length: 512}, empty), q = meta.quantization, scale = meta.scale;
  const cell = (value, count) => Math.max(0, Math.min(count-1, Math.floor((value/q+1)*count/2)));
  const target = (data, i) => boxes[(cell(data[i],8)*16+cell(data[i+1],16))*4+cell(data[i+2],4)];
  const rig = meta.rig || CLAIRE_BLINK;
  const scan = (data, indices, animated, swaying = false) => {
    const count = indices?.length ?? data.length/3;
    for (let n = 0; n < count; n++) {
      const i = (indices ? indices[n] : n)*3;
      const box = target(data, i);
      const rest = axes.map(a => data[i+a]/q*scale+meta.center[a]);
      const cosmetic = animated ? cosmeticBounds(rest, profile, rig, meta.expressionGainScale ?? 1)
        : swaying ? [[-HAIR_SWAY_LIMIT[0], 0, -HAIR_SWAY_LIMIT[1]], [HAIR_SWAY_LIMIT[0], 0, HAIR_SWAY_LIMIT[1]]]
          : [[0, 0, 0], [0, 0, 0]];
      include(box, axes.map(a => (animated ? motion?.minimum[i+a] ?? data[i+a] : data[i+a])/q+cosmetic[0][a]/scale));
      include(box, axes.map(a => (animated ? motion?.maximum[i+a] ?? data[i+a] : data[i+a])/q+cosmetic[1][a]/scale));
    }
  };
  scan(skin, vertices, true);
  if (hair) scan(hair, hairVertices, false, physics);
  if (eyes) {
    scan(eyes, null, false);
    if (anime) for (let i = 0; i < eyes.length; i += 3) {
      const box = target(eyes, i);
      for (const sign of [-1, 1]) include(box, axes.map(a => eyes[i+a]/q
        + sign*([.42, .24, 1.4][a])/scale));
    }
  }
  const finite = boxes.filter(box => box.flat().every(Number.isFinite));
  if (!finite.length) throw Error("Native head geometry has no finite bounds.");
  if (!anime) return finite;
  return finite.map(box => {
    const world = box.map(point => point.map((v, a) => v*scale+meta.center[a]));
    return animeBounds(world).map(point => point.map((v, a) => (v-meta.center[a])/scale));
  });
}

export function movementEnvelope(boxes, meta, fit, manual, headTracking = false) {
  const fitScale = fit.scale*.9;
  const eye = [.08, 147.52, 2.26].map((v, a) => (v-meta.center[a])/meta.scale);
  const anchor = transform(manual, eye.map((v, a) => (v-fit.center[a])*fitScale));
  const ranges = headTracking ? [[-.55, .71], [-.79, .79], [-.12, .12]]
    : [[-.10, .26], [-.14, .14], [-.12, .12]];
  let result = empty();
  for (const box of boxes) {
  const local = empty();
  for (const point of corners(box)) include(local, transform(manual, point.map((v, a) => (v-eye[a])*fitScale)));
  // Bounded angle subdivisions avoid the excessive slack of one interval product.
  for (let ix = 0; ix < 4; ix++) for (let iy = 0; iy < 4; iy++) {
    const part = (range, i) => [range[0]+(range[1]-range[0])*i/4, range[0]+(range[1]-range[0])*(i+1)/4];
    const sx = trig(part(ranges[0], ix)), cx = trig(part(ranges[0], ix), true);
    const sy = trig(part(ranges[1], iy)), cy = trig(part(ranges[1], iy), true);
    const sz = trig(ranges[2]), cz = trig(ranges[2], true);
    const [x, y, z] = axes.map(a => [local[0][a], local[1][a]]);
    const ry = add(mul(cx, y), neg(mul(sx, z))), rz = add(mul(sx, y), mul(cx, z));
    const rx = add(mul(cy, x), mul(sy, rz));
    const finalX = add(mul(cz, rx), neg(mul(sz, ry)));
    const finalY = add(mul(sz, rx), mul(cz, ry));
    include(result, [finalX[0]+anchor[0], finalY[0]+anchor[1], 0]);
    include(result, [finalX[1]+anchor[0], finalY[1]+anchor[1], 0]);
  }
  }
  return {left: result[0][0], right: result[1][0], top: -result[1][1], bottom: -result[0][1]};
}
