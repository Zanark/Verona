import {idlePose, sampleIdleAction} from "./idle-life.mjs";

export const EGG_DEFAULTS = Object.freeze({enabled:false, rainbow:true, sneeze:true, headpat:true});
export const EGG_DURATION = Object.freeze({rainbow:5200, sneeze:2700, headpat:2300});
const smooth = x => { x=Math.max(0,Math.min(1,x));return x*x*(3-2*x); };
const pulse = (t,a,b,c,d) => smooth((t-a)/(b-a))*(1-smooth((t-c)/(d-c)));

export class EasterEggs {
  constructor() {
    this.settings={...EGG_DEFAULTS,enabled:false};
    this.pose=idlePose();
    this.numericFields=Object.keys(this.pose).filter(key=>typeof this.pose[key]==="number");
    this.cooldown=0;
    this.reset();
  }
  configure(value) {
    if(!value||Object.keys(value).length!==4
        ||Object.keys(EGG_DEFAULTS).some(key=>typeof value[key]!=="boolean"))
      throw new Error("Invalid interaction policy; Easter eggs must remain disabled.");
    this.settings={...value};
    this.reset();
  }
  reset() {
    this.kind=null;this.moving=false;this.started=0;this.lastFrame=null;
    this.clearGesture();
  }
  clearGesture() {
    this.previous=null;this.angle=0;this.circleStart=0;this.noseEntered=null;this.noseArmed=null;
    this.patDirection=0;this.patTravel=0;this.pats=0;this.patTime=0;
  }
  trigger(kind,now) {
    if(this.moving||now<this.cooldown||!this.settings.enabled||!this.settings[kind])return false;
    this.kind=kind;this.started=now;this.moving=true;this.lastFrame=now;
    this.cooldown=now+EGG_DURATION[kind]+12000;
    this.clearGesture();
    return true;
  }
  input(x,y,crown,now) {
    if(!this.settings.enabled||this.moving||now<this.cooldown)return false;
    if(![x,y,crown.x,crown.y,now].every(Number.isFinite)){this.clearGesture();return false;}
    const old=this.previous;
    if(old&&now-old.time<16)return false;
    this.previous={x,y,time:now};
    if(!old||now-old.time>800){
      this.angle=0;this.circleStart=now;this.noseEntered=null;
      this.noseArmed=Math.hypot(x,y)>.3?now:null;this.pats=0;this.patTravel=0;
      return false;
    }
    if(now-old.time>400){this.angle=0;this.circleStart=now;this.pats=0;this.patTravel=0;}
    const radius=Math.hypot(x,y),previousRadius=Math.hypot(old.x,old.y);
    if(radius>.3&&this.noseEntered===null)this.noseArmed=now;
    if(radius<.17&&this.noseEntered===null&&this.noseArmed!==null&&now-this.noseArmed<800){
      this.noseEntered=now;this.noseArmed=null;
    }
    if(radius>.3&&this.noseEntered!==null) {
      const held=now-this.noseEntered;this.noseEntered=null;
      if(held>=80&&held<=650&&this.trigger("sneeze",now))return true;
    }
    const inCrown=Math.abs(y-crown.y)<.38&&Math.abs(x-crown.x)<1.25;
    if(inCrown&&Math.abs(old.y-crown.y)<.48) {
      const dx=x-old.x, direction=Math.sign(dx);
      if(Math.abs(dx)>.015) {
        if(direction!==this.patDirection) {
          if(Math.abs(this.patTravel)>.42&&now-this.patTime<2000)this.pats++;
          else this.pats=0;
          this.patTravel=0;this.patDirection=direction;this.patTime=now;
        }
        this.patTravel+=dx;
        if(this.pats>=3&&this.trigger("headpat",now))return true;
      }
    } else if(now-this.patTime>350){this.pats=0;this.patTravel=0;this.patDirection=0;}
    if(radius>.4&&radius<2.8&&previousRadius>.4&&previousRadius<2.8) {
      const delta=Math.atan2(old.x*y-old.y*x,old.x*x+old.y*y);
      if(now-this.circleStart>6500){this.angle=0;this.circleStart=now;}
      if(Math.abs(delta)<1.2) {
        if(delta*this.angle<0&&Math.abs(delta)>.04){this.angle=0;this.circleStart=now;}
        this.angle+=delta;
        if(Math.abs(this.angle)>=8*Math.PI&&this.trigger("rainbow",now))return true;
      } else this.angle=0;
    } else {this.angle=0;this.circleStart=now;}
    return false;
  }
  sample(now,allowed=true) {
    if(!allowed||!this.settings.enabled
        ||this.moving&&this.lastFrame!==null&&(now<this.lastFrame||now-this.lastFrame>350))this.reset();
    this.lastFrame=now;
    if(!this.moving)return null;
    const elapsed=now-this.started;
    if(elapsed>=EGG_DURATION[this.kind]){this.reset();return null;}
    if(this.kind==="sneeze")return sampleIdleAction("sneeze",elapsed,1,this.pose);
    const p=this.pose;
    for(const key of this.numericFields)p[key]=0;
    p.id=null;p.side=1;p.moving=true;
    if(this.kind==="headpat") {
      const e=pulse(elapsed/2300,0,.2,.65,1);
      p.squeeze=.78*e;p.smile=.35*e;p.pitch=-.055*e;p.roll=.055*e;
    } else {
      const t=elapsed/1000,dizzy=pulse(t,0,.25,.85,1.4);
      const flow=pulse(t,1.1,1.4,3.3,3.9);
      p.roll=.085*Math.sin(t*9)*dizzy;p.pitch=.08*pulse(t,.95,1.3,3.35,4);
      p.gazeX=.18*Math.sin(t*9)*dizzy;p.gazeY=.13*Math.cos(t*9)*dizzy;
      p.gazeWeight=dizzy;p.squeeze=.35*flow;p.furrow=.3*flow;p.yawn=.48*pulse(t,1.1,1.35,3.32,3.9);
    }

    return p;
  }
}

export function featureAnchors(data,meta,profile,warp=p=>p,hair=null) {
  const target=warp([profile.mouth[0],profile.mouth[1]+4.2,profile.depth[0]+3]);
  let distance=Infinity,nose=null,crown=null;
  for(const [index,points] of [data,hair].entries())if(points)for(let i=0;i<points.length;i+=3) {
    const p=[0,1,2].map(a=>points[i+a]/meta.quantization*meta.scale+meta.center[a]);
    if(index===0) {
      const d=8*(p[0]-target[0])**2+2*(p[1]-target[1])**2+(p[2]-target[2])**2;
      if(d<distance){distance=d;nose=p;}
    }
    if(Math.abs(p[0]-target[0])<4&&(!crown||p[1]>crown[1]))crown=p;
  }
  if(!nose||!crown)throw new Error("Cannot locate finite face interaction anchors.");
  return {nose,crown};
}

export function projectFeature(point,meta,fit,fitScale,pose) {
  const p=point.map((v,a)=>((v-meta.center[a])/meta.scale-fit.center[a])*fitScale);
  return [0,1,2].map(a=>pose.rotation[a]*p[0]+pose.rotation[a+3]*p[1]+pose.rotation[a+6]*p[2]+pose.offset[a]);
}
