export const HAIR_MOTION_GAIN = 1.5;
export const HAIR_SWAY_LIMIT = Object.freeze([1.5, 1.25].map(limit => limit*HAIR_MOTION_GAIN));
export const dynamicHairStyle = style => style === "claire" || style === "curls";

const clamp = (v, limit) => Math.max(-limit, Math.min(limit, v));
const BEND_LIMIT = [.9, .65];
const TWIST_LIMIT = .045;

export class HairPhysics {
  constructor() {
    this.offset = new Float32Array(2);
    this.tipOffset = new Float32Array(2);
    this.twist = 0;
    this.velocity = new Float64Array(5);
    this.previous = new Float64Array(9);
    this.angularVelocity = new Float64Array(3);
    this.time = null;
    this.style = null;
    this.moving = false;
  }

  reset() {
    this.offset.fill(0);
    this.tipOffset.fill(0);
    this.twist = 0;
    this.velocity.fill(0);
    this.angularVelocity.fill(0);
    this.time = null;
    this.style = null;
    this.moving = false;
  }

  sample(now, rotation, enabled, style = "claire") {
    if (!enabled || !dynamicHairStyle(style)) {
      if (this.time !== null) this.reset();
      return this.offset;
    }
    const elapsed = this.time === null ? 0 : (now-this.time)/1000;
    const gx = -rotation[1]*.6, gz = -rotation[7]*.45;
    if (elapsed < 0 || elapsed > .25 || this.time === null || this.style !== style) {
      this.reset();
      this.time = now;
      this.style = style;
      this.previous.set(rotation);
      this.offset[0] = gx; this.offset[1] = gz;
      this.tipOffset[0] = gx*4/3; this.tipOffset[1] = gz*4/3;
      return this.offset;
    }
    if (elapsed < .001) return this.offset;
    let wx = 0, wy = 0, wz = 0;
    for (let column = 0; column < 9; column += 3) {
      wx += this.previous[column+1]*rotation[column+2]-this.previous[column+2]*rotation[column+1];
      wy += this.previous[column+2]*rotation[column]-this.previous[column]*rotation[column+2];
      wz += this.previous[column]*rotation[column+1]-this.previous[column+1]*rotation[column];
    }
    const speed = Math.hypot(wx, wy, wz)/(2*elapsed);
    const factor = Math.min(1, 3/Math.max(speed, .000001))/(2*elapsed);
    wx *= factor; wy *= factor; wz *= factor;
    // Acceleration, not constant turn speed, transfers an inertial impulse.
    for (let axis = 0; axis < 3; axis++) {
      const change = rotation[axis*3]*(wx-this.angularVelocity[0])
        +rotation[axis*3+1]*(wy-this.angularVelocity[1])
        +rotation[axis*3+2]*(wz-this.angularVelocity[2]);
      if (axis === 0) { this.velocity[1] += 5*change; this.velocity[3] += 9*change; }
      if (axis === 2) { this.velocity[0] -= 5*change; this.velocity[2] -= 9*change; }
      if (axis === 1) this.velocity[4] -= .55*change;
    }
    this.angularVelocity[0] = wx; this.angularVelocity[1] = wy; this.angularVelocity[2] = wz;
    this.previous.set(rotation);
    this.time = now;
    const duration = Math.min(.05, elapsed), steps = Math.ceil(duration*120);
    const dt = duration/steps, frequency = style === "curls" ? 11 : 9;
    for (let step = 0; step < steps; step++) {
      for (let mode = 0; mode < 5; mode++) {
        const axis = mode%2, tip = mode >= 2 && mode < 4;
        const target = mode === 4 ? 0 : (axis ? gz : gx)*(tip ? 1/3 : 1)
          +(tip ? this.offset[axis] : 0);
        const limit = mode === 4 ? TWIST_LIMIT : BEND_LIMIT[axis];
        const rate = frequency*(tip ? .8 : mode === 4 ? 1.1 : 1);
        let x = mode === 4 ? this.twist : (tip ? this.tipOffset[axis] : this.offset[axis]);
        let v = this.velocity[mode]+(rate*rate*(target-x)-1.7*rate*this.velocity[mode])*dt;
        x += v*dt;
        if (Math.abs(x) > limit) { x = clamp(x, limit); v = 0; }
        if (Math.abs(x-target) < .0001 && Math.abs(v) < .001) { x = target; v = 0; }
        if (mode === 4) this.twist = x;
        else (tip ? this.tipOffset : this.offset)[axis] = x;
        this.velocity[mode] = v;
      }
    }
    this.moving = this.velocity.some(v => v !== 0) || Math.abs(this.offset[0]-gx) >= .0001
      || Math.abs(this.offset[1]-gz) >= .0001 || Math.abs(this.twist) >= .0001
      || Math.abs(this.tipOffset[0]-this.offset[0]-gx/3) >= .0001
      || Math.abs(this.tipOffset[1]-this.offset[1]-gz/3) >= .0001;
    return this.offset;
  }
}

export const HAIR_PHYSICS_GLSL = `
uniform vec2 hairSway, hairTipSway;
uniform float hairTwist;
uniform bool hairFade;
uniform vec3 hairFadeCenter, hairFadeAxes;
const float hairMotionGain = ${HAIR_MOTION_GAIN.toFixed(1)};
void swayHair(inout vec3 position, inout vec3 normal, vec3 worldRest, float scale) {
  if (hairFade || (all(equal(hairSway, vec2(0.0))) &&
    all(equal(hairTipSway, vec2(0.0))) && hairTwist == 0.0)) return;
  float u = clamp((155.5-worldRest.y)/26.0, 0.0, 1.0);
  float root = 3.0*(1.0-u)*u*u, tip = u*u*u;
  float gradient = u > 0.0 && u < 1.0 ? -1.0/26.0 : 0.0;
  float rootY = (6.0*u-9.0*u*u)*gradient, tipY = 3.0*u*u*gradient;
  vec2 lever = clamp(worldRest.xz-vec2(0.0,-5.7), vec2(-12.0), vec2(12.0));
  vec2 tangent = vec2(-lever.y, lever.x);
  vec2 displacement = hairSway*root+hairTipSway*tip+hairTwist*tip*tangent;
  vec2 derivative = hairSway*rootY+hairTipSway*tipY+hairTwist*tipY*tangent;
  displacement *= hairMotionGain;
  derivative *= hairMotionGain;
  float twist = hairTwist*hairMotionGain;
  vec2 leverDerivative = vec2(abs(worldRest.x) < 12.0 ? 1.0 : 0.0,
    abs(worldRest.z+5.7) < 12.0 ? 1.0 : 0.0);
  mat3 jacobian = mat3(
    1.0,0.0,twist*tip*leverDerivative.x,
    derivative.x,1.0,derivative.y,
    -twist*tip*leverDerivative.y,0.0,1.0);
  position.xz += displacement/scale;
  normal = normalize(transpose(inverse(jacobian))*normal);
}
`;
