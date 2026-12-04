import {CLAIRE_BLINK} from "./blinking.mjs";

// The same complete-pose map as scripts/anime_claire.py:anime_warp.
export function animePoint([x, y, z]) {
  const smooth = (a, b, v) => {
    const t = Math.max(0, Math.min(1, (v-a)/(b-a)));
    return t*t*(3-2*t);
  };
  const front = smooth(-3, 0, z), head = smooth(132, 136, y), cx = .08;
  const sq = v => v*v, fourth = v => sq(sq(v)), sixth = v => sq(v)*fourth(v);
  const jaw = Math.exp(-sq((y-137.8)/3.6)), cheek = Math.exp(-sq((y-143.7)/2.3));
  const q = [cx+(x-cx)*(1-head*(.23*jaw+.045*cheek)),
    y+head*(y<148 ? .115*(148-y) : .035*(y-148)),
    z+front*head*(.35*Math.exp(-sq((Math.abs(x-cx)-4.2)/2.1)-sq((y-144.2)/2.3))
      -1.05*Math.exp(-fourth((x-cx)/1.35)-fourth((y-143.6)/2.7)))];
  for (const [ex, ey] of CLAIRE_BLINK.centers) {
    const orbital = Math.exp(-fourth((x-ex)/2.15)-sq((y-ey)/2.2))*front;
    q[0] += .22*(x-ex)*orbital;
    q[1] += (.56*(y-ey)+.10*(Math.abs(x-cx)-3.02))*orbital;
  }
  q[0] -= .10*(x-cx)*Math.exp(-sixth((x-cx)/3.1)-sixth((y-140.2)/1.8))*front;
  return q;
}

export function animeFitPositions(data, meta) {
  const result = new Int16Array(data.length);
  for (let i=0; i<data.length; i+=3) {
    const p = animePoint([0,1,2].map(a => data[i+a]/meta.quantization*meta.scale+meta.center[a]));
    for (let a=0; a<3; a++) {
      const value = Math.round((p[a]-meta.center[a])/meta.scale*meta.quantization);
      if (!Number.isFinite(value) || Math.abs(value)>32767) throw new Error("Akari fitting exceeds finite packed bounds.");
      result[i+a] = value;
    }
  }
  return result;
}

export const ANIME_GLSL = `
  uniform bool animeHead, animeLit;
  float animeSquare(float x) { return x*x; }
  float animeFourth(float x) { return animeSquare(animeSquare(x)); }
  float animeSixth(float x) { return animeSquare(x)*animeFourth(x); }
  vec3 animeWarp(vec3 p) {
    float x=p.x, y=p.y, z=p.z, cx=.08;
    float front=smoothstep(-3.,0.,z), head=smoothstep(132.,136.,y);
    float jaw=exp(-animeSquare((y-137.8)/3.6)), cheek=exp(-animeSquare((y-143.7)/2.3));
    vec3 q=p;
    q.x=cx+(x-cx)*(1.-head*(.23*jaw+.045*cheek));
    q.y+=head*(y<148. ? .115*(148.-y) : .035*(y-148.));
    q.z+=front*head*(.35*exp(-animeSquare((abs(x-cx)-4.2)/2.1)-animeSquare((y-144.2)/2.3))
      -1.05*exp(-animeFourth((x-cx)/1.35)-animeFourth((y-143.6)/2.7)));
    for(int i=0;i<2;i++) {
      vec3 eye=i==0 ? blinkCenterA : blinkCenterB;
      float orbital=exp(-animeFourth((x-eye.x)/2.15)-animeSquare((y-eye.y)/2.2))*front;
      q.x+=.22*(x-eye.x)*orbital;
      q.y+=(.56*(y-eye.y)+.10*(abs(x-cx)-3.02))*orbital;
    }
    q.x-=.10*(x-cx)*exp(-animeSixth((x-cx)/3.1)-animeSixth((y-140.2)/1.8))*front;
    return q;
  }
`;
