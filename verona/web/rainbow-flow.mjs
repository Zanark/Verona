export const FLOW = Object.freeze({start:1.35,stop:3.3,life:.72,gravity:55,drops:16});
export const FLOW_RESERVE = Object.freeze({side:12,top:12,bottom:27});

export function liquidPoint(origin,velocity,age) {
  return origin.map((v,i)=>v+velocity[i]*age-(i===1?.5*FLOW.gravity*age*age:0));
}

export class RainbowFlow {
  constructor(gl) {
    this.gl=gl;
    const vertex=`#version 300 es
      precision highp float;
      uniform vec3 origin,velocity;
      uniform float time,unit,zoom,aspect;
      uniform bool droplets;
      out vec3 normal;
      out float hue,alive;
      const float PI=3.14159265359;
      void main(){
        int corner=gl_VertexID%6;
        vec2 q=corner==0?vec2(0,0):corner==1?vec2(1,0):corner==2?vec2(0,1):
          corner==3?vec2(0,1):corner==4?vec2(1,0):vec2(1,1);
        float age,radius;vec3 offset,launch=velocity;
        if(droplets){
          float born=1.35+float(gl_InstanceID)*1.95/16.;
          age=time-born;
          alive=step(0.,age)*(1.-step(.72,age));
          age=clamp(age,0.,.72);
          launch+=vec3(3.1*sin(float(gl_InstanceID)*13.),0,cos(float(gl_InstanceID)*7.));
          int cell=gl_VertexID/6;
          float theta=(float(cell%8)+q.x)*2.*PI/8.;
          float phi=(float(cell/8)+q.y)*PI/4.;
          normal=vec3(sin(phi)*cos(theta),cos(phi),sin(phi)*sin(theta));
          radius=(.2+.08*sin(float(gl_InstanceID)*5.))*pow(max(0.,1.-age/.72),.4);
          offset=normal*radius;
          hue=fract(float(gl_InstanceID)*.618);
        }else{
          int cell=gl_VertexID/6;
          age=(float(cell/10)+q.y)*.72/36.;
          float theta=(float(cell%10)+q.x)*2.*PI/10.;
          float born=time-age;
          launch+=vec3(1.7*sin(born*12.),.5*sin(born*17.),1.2*sin(born*9.));
          alive=step(1.35,born)*(1.-step(3.3,born));
          float taper=smoothstep(1.35,1.43,born)*(1.-smoothstep(3.17,3.3,born))
            *sqrt(max(0.,1.-pow(smoothstep(.66,.72,age),2.)));
          vec3 tangent=normalize(launch-vec3(0,55.*age,0));
          vec3 side=cross(tangent,vec3(0,0,1));
          side=length(side)>.001?normalize(side):vec3(1,0,0);
          vec3 front=normalize(cross(side,tangent));
          normal=normalize(side*cos(theta)+front*sin(theta)/.55);
          radius=(1.03+.09*sin(born*25.)+.035*sin(born*53.+theta*2.))*taper;
          offset=radius*(side*cos(theta)+front*.55*sin(theta));
          hue=.78*(.5+.5*cos(theta));
        }
        vec3 p=origin+(launch*age+vec3(0,-27.5*age*age,0)+offset)*unit;
        gl_Position=vec4(p.x*zoom/aspect,p.y*zoom,-p.z*.35,1);
      }`;
    const fragment=`#version 300 es
      precision highp float;
      in vec3 normal;
      in float hue,alive;
      layout(location=0) out vec4 color;
      layout(location=1) out vec4 eye;
      void main(){
        if(alive<.5)discard;
        vec3 n=normalize(normal);
        vec3 rainbow=clamp(abs(fract(hue+vec3(0,2./3.,1./3.))*6.-3.)-1.,0.,1.);
        float light=.66+.34*max(0.,dot(n,normalize(vec3(-.4,.7,1))));
        float shine=.45*pow(max(0.,dot(n,normalize(vec3(-.3,.6,1)))),28.);
        color=vec4(rainbow*light+vec3(shine),1);eye=vec4(0);
      }`;
    const program=gl.createProgram(),shaders=[];
    try {
      for(const [type,source] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]) {
        const shader=gl.createShader(type);shaders.push(shader);
        gl.shaderSource(shader,source);gl.compileShader(shader);
        if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(shader));
        gl.attachShader(program,shader);
      }
      gl.linkProgram(program);
      if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));
    } catch(error) {gl.deleteProgram(program);throw error;}
    finally {for(const shader of shaders)gl.deleteShader(shader);}
    this.program=program;this.vao=gl.createVertexArray();
    this.uniforms=Object.fromEntries(["origin","velocity","time","unit","zoom","aspect","droplets"]
      .map(name=>[name,gl.getUniformLocation(program,name)]));
  }
  draw(time,origin,velocity,unit,zoom,aspect) {
    if(time<FLOW.start||time>FLOW.stop+FLOW.life)return;
    const gl=this.gl,u=this.uniforms;
    gl.useProgram(this.program);gl.bindVertexArray(this.vao);
    gl.disable(gl.BLEND);gl.enable(gl.DEPTH_TEST);gl.depthMask(true);
    gl.uniform3fv(u.origin,origin);gl.uniform3fv(u.velocity,velocity);
    gl.uniform1f(u.time,time);gl.uniform1f(u.unit,unit);
    gl.uniform1f(u.zoom,zoom);gl.uniform1f(u.aspect,aspect);
    gl.uniform1i(u.droplets,0);gl.drawArrays(gl.TRIANGLES,0,36*10*6);
    gl.uniform1i(u.droplets,1);gl.drawArraysInstanced(gl.TRIANGLES,0,4*8*6,FLOW.drops);
    gl.bindVertexArray(null);
  }
  dispose() {
    this.gl.deleteVertexArray(this.vao);this.gl.deleteProgram(this.program);
  }
}
