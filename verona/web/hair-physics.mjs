export const HAIR_SWAY_LIMIT = Object.freeze([.45, .30]);

const clamp = (v, limit) => Math.max(-limit, Math.min(limit, v));

export class HairPhysics {
  constructor() {
    this.offset = new Float32Array(2);
    this.velocity = new Float64Array(2);
    this.previous = new Float64Array(3);
    this.time = null;
    this.moving = false;
  }

  reset() {
    this.offset.fill(0);
    this.velocity.fill(0);
    this.time = null;
    this.moving = false;
  }

  sample(now, rotation, enabled, short = false) {
    if (!enabled) {
      if (this.time !== null) this.reset();
      return this.offset;
    }
    const elapsed = this.time === null ? 0 : (now-this.time)/1000;
    if (elapsed < 0 || elapsed > .25 || this.time === null) {
      this.reset();
      this.time = now;
      this.previous[0] = rotation[6]; this.previous[1] = rotation[7]; this.previous[2] = rotation[1];
      return this.offset;
    }
    if (elapsed < .001) return this.offset;
    const stiffness = short ? .22 : 1;
    const tx = clamp(-((rotation[6]-this.previous[0])*1.1
      +(rotation[1]-this.previous[2])*.65)/elapsed, HAIR_SWAY_LIMIT[0]*stiffness);
    const tz = clamp((rotation[7]-this.previous[1])*.8/elapsed, HAIR_SWAY_LIMIT[1]*stiffness);
    this.previous[0] = rotation[6]; this.previous[1] = rotation[7]; this.previous[2] = rotation[1];
    this.time = now;
    const duration = Math.min(.05, elapsed), steps = Math.ceil(duration*120);
    const dt = duration/steps, frequency = short ? 24 : 14;
    for (let axis = 0; axis < 2; axis++) {
      const target = axis ? tz : tx, limit = HAIR_SWAY_LIMIT[axis]*stiffness;
      let x = this.offset[axis], v = this.velocity[axis];
      for (let step = 0; step < steps; step++) {
        v += (frequency*frequency*(target-x)-1.4*frequency*v)*dt;
        x += v*dt;
        if (Math.abs(x) > limit) { x = clamp(x, limit); v = 0; }
      }
      if (Math.abs(target) < .00001 && Math.abs(x) < .0001 && Math.abs(v) < .001) x = v = 0;
      this.offset[axis] = x;
      this.velocity[axis] = v;
    }
    this.moving = this.offset.some(v => v !== 0) || this.velocity.some(v => v !== 0);
    return this.offset;
  }
}

export const HAIR_PHYSICS_GLSL = `
uniform vec2 hairSway;
uniform bool hairFade;
uniform vec3 hairFadeCenter, hairFadeAxes;
void swayHair(inout vec3 position, inout vec3 normal, vec3 worldRest, float scale) {
  if (all(equal(hairSway, vec2(0.0)))) return;
  float lo = hairFade ? hairFadeCenter.y+hairFadeAxes.y*.35 : 147.5;
  float hi = hairFade ? hairFadeCenter.y+hairFadeAxes.y*.9 : 155.5;
  float t = clamp((worldRest.y-lo)/(hi-lo), 0.0, 1.0);
  float weight = t*t*(3.0-2.0*t);
  float derivative = 6.0*t*(1.0-t)/(hi-lo);
  if (!hairFade) { weight = 1.0-weight; derivative = -derivative; }
  position.xz += hairSway*weight/scale;
  normal = normalize(vec3(normal.x,
    normal.y-derivative*dot(hairSway, normal.xz), normal.z));
}
`;
