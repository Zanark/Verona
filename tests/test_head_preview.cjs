const {app,BrowserWindow,nativeImage}=require("electron");
const assert=require("node:assert/strict");
const fs=require("node:fs/promises");
const path=require("node:path");
const {createHeadPreview}=require("../desktop/head-preview.cjs");
const argument=prefix=>process.argv.find(value=>value.startsWith(prefix)).slice(prefix.length);
const output=path.resolve(argument("--qualification-output="));
app.setPath("userData",path.resolve(argument("--user-data-dir=")));
app.setPath("sessionData",path.resolve(argument("--user-data-dir=")));
app.whenReady().then(async()=>{
  await fs.mkdir(output,{recursive:true});
  const window=new BrowserWindow({show:false,width:320,height:240,useContentSize:true,
    webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false}});
  await window.loadURL("data:text/html,"+encodeURIComponent(
    '<style>body{background:#18d36e;color:#171c26;font:28px sans-serif}</style><p>Owned head fixture</p>'));
  const messages=[],capture=createHeadPreview(window.webContents,value=>messages.push(value));
  await capture("a".repeat(32));
  assert.equal(messages.length,1);assert.equal(messages[0].error,undefined);
  assert.equal(window.isVisible(),false);assert.equal(window.isFocused(),false);
  const data=Buffer.from(messages[0].image.split(",")[1],"base64");
  assert(data.length<=20000);assert(Buffer.byteLength(JSON.stringify(messages[0]))<32768);
  const image=nativeImage.createFromBuffer(data);
  assert.deepEqual(image.getSize(),{width:160,height:120});
  await fs.writeFile(path.join(output,"owned-head-preview.jpg"),data);
  let release,options;
  const held=createHeadPreview({capturePage:(_,value)=>{
    options=value;return new Promise(resolve=>{release=resolve;});
  }},value=>messages.push(value));
  const first=held("b".repeat(32));await Promise.resolve();
  held("c".repeat(32));assert.match(messages.at(-1).error,/already pending/);
  assert.equal(options.stayHidden,true);release(image);await first;
  const broken=createHeadPreview({capturePage(){throw new Error("Fixture capture unavailable.");}},
    value=>messages.push(value));
  await broken("d".repeat(32));assert.match(messages.at(-1).error,/Fixture capture unavailable/);
  const oversized=createHeadPreview({capturePage:async()=>({
    getSize:()=>({width:160,height:160}),resize:()=>({toJPEG:()=>Buffer.alloc(20001)})})},
    value=>messages.push(value));
  await oversized("e".repeat(32));assert.match(messages.at(-1).error,/oversized/);
  await fs.writeFile(path.join(output,"preview-report.json"),JSON.stringify({
    scope:"Actual sandboxed Electron own-content capture, not desktop or live-head acceptance.",
    checks:["Bounded JPEG preserves aspect and fits existing native acknowledgement limit.",
      "Hidden capture never shows/focuses the fixture window.","One in-flight native capture.",
      "Synchronous capture failures and oversized images report preview-specific errors."],bytes:data.length},null,2));
  window.destroy();
  app.exit(0);
}).catch(error=>{console.error(error.stack);app.exit(1);});
