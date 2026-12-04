function createHeadPreview(contents, report) {
  let pending=false;
  return id=>{
    if(pending){
      report({event:"preview",id,error:"An owned head capture is already pending."});
      return;
    }
    pending=true;
    return Promise.resolve().then(()=>contents.capturePage(undefined,{stayHidden:true})).then(image=>{
      const {width,height}=image.getSize(),scale=Math.min(160/width,160/height,1);
      if(!width||!height)throw new Error("The owned head surface has no preview pixels.");
      const jpeg=image.resize({width:Math.max(1,Math.round(width*scale)),
        height:Math.max(1,Math.round(height*scale))}).toJPEG(70);
      if(jpeg.length>20000)throw new Error("The bounded head preview is oversized.");
      report({event:"preview",id,image:`data:image/jpeg;base64,${jpeg.toString("base64")}`});
    }).catch(error=>report({event:"preview",id,error:error.message.slice(0,300)}))
      .finally(()=>{pending=false;});
  };
}
module.exports={createHeadPreview};
