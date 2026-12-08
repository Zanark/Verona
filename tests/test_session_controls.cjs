const {app, BrowserWindow} = require("electron");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const value = prefix => process.argv.find(arg=>arg.startsWith(prefix)).slice(prefix.length);
const output = path.resolve(value("--qualification-output="));
app.setPath("userData",path.resolve(value("--user-data-dir=")));
app.setPath("sessionData",path.resolve(value("--user-data-dir=")));
const report = {checks:[]};
app.whenReady().then(async()=>{
  await fs.mkdir(output,{recursive:true});
  const source=(await fs.readFile(path.join(__dirname,"..","verona","web","session-controls.mjs"),"utf8"))
    .replace("export function attachSessionControls","function attachSessionControls");
  const css=await fs.readFile(path.join(__dirname,"..","verona","web","session-controls.css"),"utf8");
  const html=await fs.readFile(path.join(__dirname,"..","verona","web","index.html"),"utf8");
  const toolbar=html.slice(html.indexOf('  <div id="overlay-toolbar"'),html.indexOf('  <p id="overlay-error"'));
  const appSource=await fs.readFile(path.join(__dirname,"..","verona","web","app.js"),"utf8");
  const voiceSource=appSource.slice(appSource.indexOf("let selectedVoice ="),
    appSource.indexOf("function syncVoiceControls("));
  const collapse=appSource.slice(appSource.indexOf("function collapseOverlayTools()"),
    appSource.indexOf('$("framing").addEventListener'));
  const window=new BrowserWindow({show:false,webPreferences:{
    sandbox:true,nodeIntegration:false,contextIsolation:true}});
  for(const original of [true,false]){
    const base=await fs.readFile(path.join(__dirname,"..","verona","web",original?"style.css":"mpfb.css"),"utf8");
    await window.loadURL("data:text/html,"+encodeURIComponent(`<html class="desktop overlay"><head><style>${base}\n${css}</style><title>Verona | Owned pin fixture | ${original?"Claire":"MPFB"}</title></head><body>`+
      (original?toolbar+'<aside><label><input id="pin-overlay" type="checkbox" checked>Old pin label</label></aside>':"")+
      "</body></html>"));
    const result=await window.webContents.executeJavaScript(`(async()=>{
      const calls=[],errors=[],updates=[];
      const desktop={command:async(action,value)=>{calls.push({action,value});return {pinned:value};},
        agentControls:async value=>updates.push(value)};
      const existing=document.getElementById("pin-overlay");
      if(existing)existing.addEventListener("input",()=>desktop.command("pin",existing.checked));
      const $=id=>document.getElementById(id);
      if(existing){${collapse}}
      ${source}
      const voice=document.createElement("select");voice.id="voice";
      for(const name of ["Kokoro Heart","Kokoro Bella"]){
        const option=document.createElement("option");option.value=option.textContent=name;voice.append(option);
      }
      document.body.append(voice);
      let finishVoice;
      window.veronaVoice={select:async value=>{
        await new Promise(resolve=>finishVoice=resolve);voice.value=value;
      }};
      const controls=attachSessionControls(desktop,error=>errors.push(error.message));
      let confirmed=false;
      const changing=controls.apply({voice:"Kokoro Bella"}).then(()=>confirmed=true);
      await Promise.resolve();
      if(confirmed||voice.value!=="Kokoro Heart")throw Error("Voice change acknowledged before ownership.");
      finishVoice();await changing;
      if(voice.value!=="Kokoro Bella")throw Error("Confirmed voice not applied.");
      window.veronaVoice.select=async()=>{throw Error("Voice occupied by another head.");};
      let rejected=false;
      try{await controls.apply({voice:"Kokoro Heart"});}catch(error){rejected=error.message.includes("occupied");}
      if(!rejected||voice.value!=="Kokoro Bella")throw Error("Rejected voice changed selection.");
      const pin=document.getElementById("pin-overlay");
      const label=document.querySelector(".session-label");
      const visible=element=>element.getClientRects().length>0;
      const initial=controls.describe().find(item=>item.id==="pin-overlay");
      const initiallyHidden=!visible(pin)&&!visible(label);
      controls.apply({"pin-overlay":false});await Promise.resolve();
      const off=pin.checked;
      const toggle=document.getElementById("overlay-toggle")||document.querySelector(".session-menu summary");
      toggle.click();
      const expanded=visible(pin)&&visible(label);
      let dismisses=true;
      if(!existing){
        document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true}));
        dismisses=!visible(pin)&&document.activeElement===toggle;
        toggle.click();
        document.body.dispatchEvent(new Event("pointerdown",{bubbles:true}));
        dismisses=dismisses&&!visible(pin);toggle.click();
      }
      pin.click();await Promise.resolve();
      const final=pin.checked;
      toggle.click();
      const collapsedAgain=!visible(pin)&&!visible(label);
      const sameControl=!existing||existing===pin;
      const target=toggle.getBoundingClientRect();
      return {initial,initiallyHidden,expanded,collapsedAgain,off,final,sameControl,calls,errors,dismisses,
        target:{width:target.width,height:target.height},
        identity:label.textContent===document.title,
        count:document.querySelectorAll("#pin-overlay").length};
    })()`,true);
    assert.equal(result.initial.value,true);
    assert.equal(result.initial.label,"Always on top");
    assert.equal(result.initial.disabled,false);
    assert.equal(result.initiallyHidden,true);assert.equal(result.expanded,true);
    assert.equal(result.collapsedAgain,true);assert.equal(result.identity,true);
    assert.equal(result.off,false);assert.equal(result.final,true);
    assert.equal(result.sameControl,true);assert.equal(result.count,1);
    assert.equal(result.dismisses,true);
    assert(result.target.width>=24&&result.target.height>=24);
    assert.deepEqual(result.errors,[]);
    assert.deepEqual(result.calls,[{action:"pin",value:false},{action:"pin",value:true}]);
    report.checks.push(original?"Claire: pin/name hidden in collapsed original menu; expand/collapse, direct and hidden-menu manager toggles pass.":
      "MPFB: pin/name hidden in collapsed native details menu; expand/collapse, direct and hidden-menu manager toggles pass.");
  }
  const voiceResult=await window.webContents.executeJavaScript(`(async()=>{
    const $=id=>document.getElementById(id);
    let busy=false,agentLocked=false,serverVoice="Kokoro Heart",mode="ok",posts=0,inspections=0,cleared=0;
    const clearClip=()=>cleared++,clearPreview=()=>cleared++,syncVoiceControls=()=>{};
    const request=async(path,options)=>{
      if(path==="/api/session"){
        inspections++;
        if(mode==="unknown")throw Error("Inspection unavailable.");
        return {json:async()=>({defaultVoice:serverVoice})};
      }
      posts++;
      const {voice}=JSON.parse(options.body);
      if(mode==="occupied"||mode==="unknown")throw Error("Voice reserved by another head.");
      serverVoice=voice;
      if(mode==="lost")throw Error("Response lost.");
      return {json:async()=>({voice:serverVoice})};
    };
    ${voiceSource}
    selectedVoice=serverVoice;$("voice").value=selectedVoice;
    await selectVoice("Kokoro Bella");
    if(selectedVoice!=="Kokoro Bella"||$("voice").value!==selectedVoice)throw Error("Unconfirmed selected voice.");
    mode="occupied";
    try{await selectVoice("Kokoro Heart");throw Error("Collision accepted.");}
    catch(error){if(!error.message.includes("another head"))throw error;}
    if(selectedVoice!=="Kokoro Bella")throw Error("Collision changed voice.");
    mode="lost";
    try{await selectVoice("Kokoro Heart");throw Error("Lost response hidden.");}
    catch(error){if(!error.message.includes("Response lost"))throw error;}
    if(selectedVoice!=="Kokoro Heart"||$("voice").value!==selectedVoice)throw Error("Authoritative inspection ignored.");
    mode="unknown";
    try{await selectVoice("Kokoro Bella");throw Error("Uncertainty hidden.");}
    catch(error){if(!error.message.includes("Reload before speech"))throw error;}
    if(!voiceUncertain||!$("voice").disabled)throw Error("Uncertain selection not blocked.");
    const before=posts;
    try{await selectVoice("Kokoro Bella");}catch(error){}
    if(posts!==before||posts!==4||inspections!==3||cleared!==8)throw Error("Selection mutation retried.");
    return {posts,inspections,blocked:voiceUncertain};
  })()`,true);
  assert.deepEqual(voiceResult,{posts:4,inspections:3,blocked:true});
  report.checks.push("Voice controls await ownership on both layouts, reject occupied choices, inspect lost responses once and block unresolved state without replay.");
  report.nativeTabs=[];
  window.setContentSize(320,180);
  for(const original of [true,false]){
    const base=await fs.readFile(path.join(__dirname,"..","verona","web",original?"style.css":"mpfb.css"),"utf8");
    await window.loadURL("data:text/html,"+encodeURIComponent(`<html class="desktop overlay"><head><style>${base}\n${css}
      body{height:100vh;background:repeating-linear-gradient(45deg,#d9e7ff 0 30px,#34486b 30px 60px)!important}
      </style></head><body>${original?toolbar:""}<input id="follow-eyes" type="checkbox"></body></html>`));
    const result=await window.webContents.executeJavaScript(`(async()=>{
      ${source}
      const menus=[],errors=[];let notify;
      const controls=attachSessionControls({command:async()=>{},agentControls:async()=>{},
        headMenu:async(state,bounds)=>menus.push({state,bounds}),onMenuAction:handler=>notify=handler},e=>errors.push(e.message));
      const tab=document.querySelector(".head-control-tab"),toggle=document.getElementById("overlay-toggle");
      const grip=tab.querySelector(".head-drag-grip"),box=tab.getBoundingClientRect();
      toggle.click();await Promise.resolve();await notify({id:"visibility",open:true});
      const opened=toggle.getAttribute("aria-expanded")==="true";
      await notify({id:"visibility",open:false});
      return {box:{x:box.x,y:box.y,width:box.width,height:box.height},
        target:menus[0]?.bounds,opened,collapsed:toggle.getAttribute("aria-expanded")==="false",
        visible:toggle.getClientRects().length>0,buttons:tab.querySelectorAll("button").length,
        icon:toggle.querySelectorAll("svg").length,text:tab.textContent.trim(),
        grip:getComputedStyle(grip).webkitAppRegion,buttonRegion:getComputedStyle(toggle).webkitAppRegion,
        gripWidth:grip.getBoundingClientRect().width,gripHeight:grip.getBoundingClientRect().height,
        dots:getComputedStyle(grip,"::before").backgroundImage,
        tracking:controls.describe().find(c=>c.id==="follow-eyes"),errors};
    })()`,true);
    assert.equal(result.visible,true);assert.equal(result.opened,true);assert.equal(result.collapsed,true);
    assert.equal(result.buttons,1);assert.equal(result.icon,1);assert.equal(result.text,"");
    assert.equal(result.box.width,59.5);assert.equal(result.box.height,32);
    assert.equal(result.target.width,38);assert.equal(result.target.height,30);
    assert.equal(result.gripWidth/13,1.5);assert.equal(result.gripHeight,30);assert.match(result.dots,/radial-gradient/);
    assert.equal(result.target.x,result.box.x+1+result.gripWidth);
    assert.equal(result.target.x+result.target.width,result.box.x+result.box.width-1);
    assert.equal(result.grip,"drag");assert.equal(result.buttonRegion,"no-drag");
    assert.equal(result.tracking.label,"Follow cursor (eyes or head)");
    assert.equal(result.tracking.value,false);assert.deepEqual(result.errors,[]);
    report.nativeTabs.push({layout:original?"Claire":"MPFB",...result});
    const r=result.box;
    await new Promise(resolve=>setTimeout(resolve,150));
    await fs.writeFile(path.join(output,original?"claire-compact-tab.png":"mpfb-compact-tab.png"),
      (await window.webContents.capturePage({x:Math.floor(r.x)-8,y:0,width:120,height:52})).toPNG());
  }
  report.checks.push("Both native layouts expose one59.5x32glass capsule, an exactly50%wider19.5x30dotted drag area and unchanged adjacent38x30settings action without overlap; popup visibility preserves its handshake. Follow cursor does not silently enable tracking.");
  window.destroy();
  await fs.writeFile(path.join(output,"controls-report.json"),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));app.quit();
}).catch(async error=>{
  report.error=error.stack;
  await fs.mkdir(output,{recursive:true});
  await fs.writeFile(path.join(output,"controls-report.json"),JSON.stringify(report,null,2));
  console.error(error.stack);app.exit(1);
});
