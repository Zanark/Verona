module.exports=async({ev,output,fs,path})=>{
  const results=[];
  for(const kind of ["hero","xyz","appearance","physics","views"]){
    const directory=`showcase-${kind}`;
    await fs.mkdir(path.join(output,directory));
    const result=await ev(`(async()=>{
      const kind=${JSON.stringify(kind)},r=galleryRenderer,$=id=>document.getElementById(id);
      const set=(id,value)=>{const input=$(id);if(!input)throw Error("Missing showcase control: "+id);
        if(id==="framing"&&input.disabled)return;
        if(input.type==="checkbox"?input.checked===value:input.value===String(value))return;
        if(input.type==="checkbox")input.checked=value;else input.value=String(value);
        if(!["yaw","tilt","roll"].includes(id))input.dispatchEvent(new Event("input"));};
      const load=async info=>r.setClip(await(await galleryRequest(info.filename)).arrayBuffer(),info.metadata);
      const fps=10,frames=[],timelines=[];
      const canvas=$("face");canvas.style.cssText="position:fixed;inset:0;width:800px;height:800px";
      set("presentation","facemesh");set("framing","front");set("hair",false);
      set("zoom",.95);set("tilt",0);set("yaw",0);set("roll",0);set("eye-glow",1);
      set("head-opacity",100);set("eye-glow-strength",0);set("brow-preset","original");
      const neutral=galleryCatalog.clips.find(c=>c.name==="neutral");
      const parts=kind==="hero"?galleryCatalog.story:[neutral];
      let total=0;
      for(const info of parts){
        await load(info);
        const duration=kind==="hero"?info.metadata.duration:kind==="appearance"?12:kind==="views"?12:10;
        const count=Math.ceil(duration*fps);
        timelines.push({name:info.name,text:info.text||null,duration,count});
        for(let i=0;i<count;i++){
          const t=i/fps,f=t/duration;
          window.galleryTime=1000+(total+t)*1000;
          let title="",caption="";
          if(kind==="hero"){title="VERONA";caption=info.text;}
          if(kind==="xyz"){
            set("yaw",.65*Math.sin(t*1.1));set("tilt",.22*Math.sin(t*.8));set("roll",.13*Math.sin(t*1.4));
            title="One face. Three axes.";caption="Authored yaw, pitch and roll | red mechanical optics";
          }
          if(kind==="appearance"){
            const phase=Math.min(3,Math.floor(t/3));
            set("brow-preset",["original","bold","angular","fine-arch"][phase]);
            set("eye-glow-strength",[0,100,200,150][phase]);set("eye-glow-opacity",phase===3?"ignore":"follow");
            set("head-opacity",phase===3?25:100);
            title=["Original eyebrows","Bold eyebrows","Angular eyebrows","Fine arch + independent eyes"][phase];
            caption=["Normal eyes (0% additional glow)","100% additional glow","200% additional glow","25% head opacity | glow ignores head fade"][phase];
          }
          if(kind==="physics"){
            set("presentation","claire");set("framing","head-neck");set("appearance","shaded");set("hair",true);
            $("hair-physics").checked=t>=5;
            set("yaw",t%5<3?.65*Math.sin((t%5)*Math.PI*2/3):0);
            title=t<5?"Hair physics OFF":"Hair physics ON";
            caption="Same authored turn, then settling | bounded secondary sway";
          }
          if(kind==="views"){
            const phase=Math.min(3,Math.floor(t/3));
            set("presentation",["claire","facemesh","facedot","uniform"][phase]);
            set("framing",phase===1?"front":"head-neck");set("hair",true);
            set("appearance","shaded");if(phase>=2){set("pattern-density",phase===2?1.5:1);set("pattern-gap",.3);}
            set("yaw",.35*Math.sin(t));set("colors",true);
            title=["Surface / color + makeup","FaceMesh / depth-occluded edges","FaceDot / surface-sampled marks","UniformPolygons / surface grid"][phase];
            caption="Shared speech, hair, crop, colors and motion | not four neural models";
          }
          r.draw(t%info.metadata.duration,0);
          r.gl.finish();if(r.gl.getError())throw Error("Showcase GL failure");
          const c=document.createElement("canvas");c.width=800;c.height=920;
          const g=c.getContext("2d");g.fillStyle="#081018";g.fillRect(0,0,800,920);
          g.drawImage(canvas,0,50,800,800);g.textAlign="center";g.textBaseline="middle";
          g.fillStyle="#d8e6e8";g.font='600 25px "Segoe UI"';g.fillText(title,400,27);
          g.fillStyle="#58edff";g.font='600 25px "Segoe UI"';
          const words=caption.split(" "),lines=[];let line="";
          for(const word of words){const next=line?line+" "+word:word;if(g.measureText(next).width>750){lines.push(line);line=word;}else line=next;}
          if(line)lines.push(line);
          lines.forEach((value,j)=>g.fillText(value,400,866+j*31));
          frames.push(c);
        }
        total+=duration;
      }
      window.galleryComposites=frames;
      return {duration:total,count:frames.length,timelines};
    })()`);
    const images=[];
    for(let i=0;i<result.count;i++){
      const png=await ev(`galleryComposites[${i}].toDataURL("image/png").split(",")[1]`);
      const filename=`${directory}/${String(i).padStart(3,"0")}.png`;
      await fs.writeFile(path.join(output,filename),Buffer.from(png,"base64"));images.push(filename);
    }
    const capture=`capture-${kind}.json`,verification=`gif-verification-${kind}.json`;
    await fs.writeFile(path.join(output,capture),JSON.stringify({
      model:"claire",filename:`showcase-vr127-${kind}.gif`,dimensions:[800,920],
      clips:[{name:kind,duration:result.duration,images}],timelines:result.timelines,
      views:["Current production renderer"],previewFps:10,sourceFps:30,silent:true,
      limits:"Offline sampled production draws and deterministic spring clock; explicit synthetic speech/expressions. Whole-phrase captions, not aligned subtitles. No human acceptance or live-FPS claim."
    },null,2));
    results.push({id:kind,capture,verification});
    await ev("galleryComposites.forEach(c=>{c.width=c.height=1;});galleryComposites=[];");
  }
  return results;
};
