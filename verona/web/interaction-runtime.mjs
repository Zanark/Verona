import {EasterEggs,featureAnchors,projectFeature} from "./easter-eggs.mjs";
import {animePoint} from "./anime-style.mjs";

export class InteractionRuntime {
  constructor(settings,liquid,hooks) {
    this.eggs=new EasterEggs();
    this.eggs.configure(settings);
    this.liquid=liquid;this.hooks=hooks;
    this.reduced=matchMedia("(prefers-reduced-motion: reduce)");
    this.reduced.addEventListener("change",()=>{
      hooks.reset();hooks.refresh();hooks.wake();
    });
  }
  reserve(envelope,fit,meta) {
    const unit=fit.scale*.9/meta.scale,bounds=this.liquid.FLOW_RESERVE;
    envelope.left-=bounds.side*unit;envelope.right+=bounds.side*unit;
    envelope.top-=bounds.top*unit;envelope.bottom+=bounds.bottom*unit;
    envelope.interactionReserve=true;
  }
  cursor(r,position) {
    const eggs=this.eggs;
    if(!this.hooks.available()||!r.cursorFeatures){eggs.clearGesture();return;}
    const x=position.screenX??position.x,y=position.screenY??position.y;
    if(r.lastInteractionCursor?.[0]===x&&r.lastInteractionCursor[1]===y)return;
    r.lastInteractionCursor=[x,y];
    const f=r.cursorFeatures;
    if(f.front<.2){eggs.clearGesture();return;}
    if(eggs.input((position.x-f.nose[0])/f.unit,(f.nose[1]-position.y)/f.unit,
      {x:(f.crown[0]-f.nose[0])/f.unit,y:(f.nose[1]-f.crown[1])/f.unit},performance.now()))
      this.hooks.refresh();
  }
  frame(r,pose,fitScale,zoom,rect,now) {
    const eggs=this.eggs;
    if(!this.hooks.available()){r.cursorFeatures=null;r.flowAnchor=null;return;}
    const hair=r.hairVisible[r.presentationId]?r.fitHairData:null;
    if(!r.featureKey||r.featureKey[0]!==r.fitData||r.featureKey[1]!==hair) {
      r.features=featureAnchors(r.fitData,r.meta,r.facialProfile,r.anime?animePoint:undefined,hair);
      r.featureKey=[r.fitData,hair];
    }
    const project=p=>projectFeature(p,r.meta,r.fit,fitScale,pose);
    const pixels=zoom*.91*rect.height/2;
    const screen=p=>{const q=project(p);return [rect.left+rect.width/2+q[0]*pixels,rect.top+rect.height/2-q[1]*pixels];};
    r.cursorFeatures={nose:screen(r.features.nose),crown:screen(r.features.crown),
      unit:5.2*fitScale/r.meta.scale*pixels,front:pose.rotation[8]};
    if(eggs.kind!=="rainbow"){r.flowAnchor=null;return;}
    const time=(now-eggs.started)/1000,{FLOW,RainbowFlow}=this.liquid;
    if(time<FLOW.start||time>FLOW.stop+FLOW.life)return;
    if(!r.flowAnchor||r.flowAnchor.started!==eggs.started) {
      const p=[r.facialProfile.mouth[0],r.facialProfile.mouth[1]-.65,r.facialProfile.depth[0]+1.25];
      r.flowAnchor={started:eggs.started,origin:project(r.anime?animePoint(p):p),
        velocity:[0,1,2].map(a=>-5*pose.rotation[a+3]+9*pose.rotation[a+6])};
    }
    try {r.rainbowFlow??=new RainbowFlow(r.gl);}
    catch(error){this.hooks.reset();this.hooks.failure(error);}
  }
  holdHead(now) {
    const time=this.eggs.kind==="rainbow"?(now-this.eggs.started)/1000:-1;
    return time>=1.1&&time<=this.liquid.FLOW.stop+this.liquid.FLOW.life;
  }
  draw(r,now,fitScale,zoom,aspect) {
    if(this.eggs.kind==="rainbow"&&r.flowAnchor)
      r.rainbowFlow?.draw((now-this.eggs.started)/1000,r.flowAnchor.origin,
        r.flowAnchor.velocity,fitScale/r.meta.scale,zoom*.91,aspect);
  }
}
