const {app, BrowserWindow} = require("electron");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const argument = prefix => process.argv.find(value=>value.startsWith(prefix)).slice(prefix.length);
const output=path.resolve(argument("--qualification-output="));
app.setPath("userData",path.resolve(argument("--user-data-dir=")));
app.setPath("sessionData",path.resolve(argument("--user-data-dir=")));
const report={checks:[],scope:"Real manager DOM/source with deterministic API fixtures; not real-head or human acceptance."};
report.captures=process.argv.includes("--no-captures")?"Explicitly omitted; DOM/layout assertions only.":"Required.";
app.whenReady().then(async()=>{
  await fs.mkdir(output,{recursive:true});
  const web=path.join(__dirname,"..","verona","web");
  const candidate=process.argv.find(value=>value.startsWith("--manager-source="))?.slice("--manager-source=".length);
  const [html,css,source]=await Promise.all(["manager.html","manager.css","manager.js"]
    .map(name=>fs.readFile(path.join(candidate||web,name),"utf8")));
  const window=new BrowserWindow({show:false,width:1280,height:1000,webPreferences:{
    sandbox:true,nodeIntegration:false,contextIsolation:true,backgroundThrottling:false,
    offscreen:process.argv.includes("--offscreen")}});
  if(process.argv.includes("--offscreen"))window.webContents.on("paint",()=>{});
  if(process.argv.includes("--capture-visible")&&!process.argv.includes("--offscreen"))window.showInactive();
  await window.loadURL("data:text/html,"+encodeURIComponent(html
    .replace('<link rel="stylesheet" href="/manager.css">',`<style>${css}</style>`)
    .replace('<script type="module" src="/manager.js"></script>',"")));
  const evaluate=code=>window.webContents.executeJavaScript(code,true);
  const capture=async name=>{
    if(!process.argv.includes("--no-captures")){
      await new Promise(resolve=>setTimeout(resolve,150));
      if(process.argv.includes("--offscreen"))await evaluate(`new Promise((resolve,reject)=>{
        const timeout=setTimeout(()=>reject(new Error("Manager animation-frame barrier timed out.")),5000);
        requestAnimationFrame(()=>requestAnimationFrame(()=>{clearTimeout(timeout);resolve();}));
      })`);
      const bytes=process.argv.includes("--offscreen")?await new Promise((resolve,reject)=>{
        const painted=(_event,_dirty,image)=>{
          if(image.isEmpty()){window.webContents.invalidate();return;}
          const bytes=image.toPNG();
          clearTimeout(timeout);window.webContents.removeListener("paint",painted);resolve(bytes);
        };
        const timeout=setTimeout(()=>{
          window.webContents.removeListener("paint",painted);
          reject(new Error("Timed out waiting for the current Manager paint."));
        },5000);
        window.webContents.on("paint",painted);window.webContents.invalidate();
      }):(await window.webContents.capturePage(undefined,{stayHidden:true})).toPNG();
      assert(bytes.length>0,"Manager capture must contain PNG bytes.");
      await fs.writeFile(path.join(output,name),bytes);
    }
  };
  await evaluate(`(async()=>{
    const control=(id,type,value,disabled=false,options=[])=>({
      id,label:id,type,value,disabled,options,min:type==="range"?"0":"",max:type==="range"?"1":"",step:"0.1"});
    const fixtureModels={claire:"Original Claire",mpfb:"Native MPFB",akari:"Akari / anime Claire"};
    const fixtureHeads=["qual-a","qual-b"].map((session,index)=>({
      session,ready:true,state:"idle",appearance:{model:index?"mpfb":"claire",colors:{}},
      controls:[control("voice","select-one","Kokoro Heart",false,[{label:"Kokoro Heart",value:"Kokoro Heart"}]),
        control("presentation","select-one","facemesh",false,[
          {label:"FaceMesh",value:"facemesh"},{label:"Polygon",value:"polygon"}]),
        control("framing","select-one","face",true,[{label:"Face only",value:"face"}]),
        control("volume","range","0.8")]}));
    const fixtureCalls=[],fixtureChoices=[];
    let fixtureAudio={spotifyDuckingPercent:10};
    let fixtureEggs={enabled:false,rainbow:true,sneeze:true,headpat:true};
    const transport={offline:false,hold:null,release:null,reject:null};
    Object.defineProperty(document,"hidden",{configurable:true,get:()=>transport.hidden===true});
    window.fetch=async(_,options)=>{
      const payload=JSON.parse(options.body);fixtureCalls.push(payload);
      if(transport.offline)throw new Error("Fixture manager connection lost.");
      if(transport.reject===payload.action){transport.reject=null;throw new Error("Fixture rejected action.");}
      const held=transport.hold===payload.action;
      const blocked=held?new Promise(resolve=>{transport.release=resolve;transport.hold=null;}):null;
      if(blocked&&payload.action!=="list")await blocked;
      let value;
      if(payload.action==="list")value={globalAudioSettings:1,easterEggSettings:1,models:fixtureModels,choices:fixtureChoices,sessions:fixtureHeads.map(({controls,...head})=>head)};
      else if(payload.action==="performance"){
        const group=(key,name,pid)=>({key,name,identity:{pid,created:pid*100},
          cpuPercent:name==="qual-a"?null:pid,workingSetBytes:pid*104857600,privateBytes:pid*52428800,
          threads:pid*3,handles:pid*10,processCount:1,partial:false,errors:[],
          readBytesPerSecond:1024,writeBytesPerSecond:512,
          history:Array.from({length:60},(_,index)=>({at:Date.now()-(59-index)*2000,
            cpuPercent:pid*(.5+.25*Math.sin(index/4)),privateBytes:pid*52428800*(.9+.08*Math.sin(index/9))})),
          processes:[{pid,name:"fixture.exe",cpuPercent:pid,workingSetBytes:104857600,
            privateBytes:52428800,peakWorkingSetBytes:120000000,threads:3,handles:10,uptimeSeconds:20}]});
        value={sampledAt:Date.now(),logicalProcessors:8,intervalSeconds:2,
          overall:group("overall","Overall",4),manager:group("manager","Manager",1),
          heads:fixtureHeads.map((head,index)=>group("head:"+head.session,head.session,index+2)),
          limits:"Normal browser tabs excluded; shared physical pages can be counted more than once."};
        if(transport.performance)value=transport.performance;
      }
      else if(payload.action==="performance-preview")value={
        image:document.createElement("canvas").toDataURL("image/jpeg"),capturedAt:Date.now()};
      else if(payload.action==="global-audio"){
        if(payload.settings)fixtureAudio={...payload.settings};
        value={audioSettings:fixtureAudio};
      }
      else if(payload.action==="easter-eggs"){
        if(payload.settings)fixtureEggs={...payload.settings};
        value={easterEggSettings:fixtureEggs};
      }
      else if(payload.action==="choose"){
        const index=fixtureChoices.findIndex(choice=>choice.choice===payload.choice);
        if(index<0)throw new Error("Fixture choice expired.");
        fixtureChoices.splice(index,1);value={session:payload.session||"Ada"};
      }
      else if(payload.action==="inspect")value=fixtureHeads.find(head=>head.session===payload.session);
      else if(payload.action==="settings"){
        const head=fixtureHeads.find(head=>head.session===payload.session);
        for(const [id,value] of Object.entries(payload.settings)){
          const spec=head.controls.find(control=>control.id===id);
          if(!head.ready||!spec||spec.disabled)throw new Error("Fixture rejected unavailable setting.");
          spec.value=value;
          if(id==="presentation")head.controls.find(control=>control.id==="framing").disabled=value==="facemesh";
        }
        value=head;
      }else if(payload.action==="configure"){
        const head=fixtureHeads.find(head=>head.session===payload.session);
        head.appearance.colors=payload.colors;value=head;
      }else if(payload.action==="say"){
        const head=fixtureHeads.find(head=>head.session===payload.session);
        head.id="1".repeat(32);head.state="generating";value=head;
      }else if(payload.action==="close"){
        const index=fixtureHeads.findIndex(head=>head.session===payload.session);
        if(index<0)throw new Error("Fixture head no longer exists.");
        fixtureHeads.splice(index,1);value={state:"closing"};
      }else if(payload.action==="create"){
        value={session:payload.session,ready:true,state:"idle",
          appearance:{model:payload.model==="random"?"mpfb":payload.model,colors:payload.colors,performanceMode:payload.performanceMode===true,
            mouthTransparency:payload.mouthTransparency===true},controls:[]};
        fixtureHeads.push(value);
      }else throw new Error("Unexpected fixture request: "+payload.action);
      const snapshot=JSON.parse(JSON.stringify(value));
      if(blocked&&payload.action==="list")await blocked;
      return {ok:true,json:async()=>snapshot};
    };
    ${source}
    window.managerTest={choose,refresh,refreshPerformance,heads:fixtureHeads,choices:fixtureChoices,calls:fixtureCalls,transport,stop:()=>clearInterval(timer),
      getPerformance:()=>performanceData,histories:resourceHistories};
  })()`);
  const rows=id=>evaluate(`Array.from(document.querySelectorAll("#${id}>label")).map(label=>({
    label:label.querySelector("span").textContent,value:label.querySelector("input,select").value,
    disabled:label.querySelector("input,select").disabled,readonly:label.querySelector("input,select").readOnly||false,
    hint:label.querySelector("small")?.textContent||""}))`);
  async function waitFor(code,label){
    const until=Date.now()+5000;
    while(Date.now()<until){if(await evaluate(code))return;await new Promise(resolve=>setTimeout(resolve,20));}
    throw new Error("Timed out: "+label);
  }
  assert.equal(await evaluate(`document.getElementById("close").getClientRects().length`),0);
  assert.equal(await evaluate(`document.getElementById("model").value`),"random");
  assert.equal(await evaluate(`document.querySelectorAll("#close").length`),1);
  assert.equal(await evaluate(`document.getElementById("eg-enabled").checked`),false);
  assert.equal(await evaluate(`document.querySelector("#easter-eggs details").open`),false);
  await evaluate(`(async()=>{
    const input=document.getElementById("eg-enabled");input.checked=true;input.dispatchEvent(new Event("input"));
    await managerTest.refresh();
  })()`);
  assert.equal(await evaluate(`document.getElementById("eg-enabled").checked`),true);
  await evaluate(`document.getElementById("easter-eggs").requestSubmit()`);
  await waitFor(`managerTest.calls.some(c=>c.action==="easter-eggs"&&c.settings?.enabled===true)`,"save universal interactions");
  await waitFor(`!document.getElementById("save-easter-eggs").disabled`,"confirmed interaction save");
  assert.match(await evaluate(`document.getElementById("eg-state").textContent`),/Saved for all heads/);
  assert.match(await evaluate(`document.getElementById("eg-state").textContent`),/Restart each head/);
  await evaluate(`(()=>{
    managerTest.transport.reject="easter-eggs";
    document.getElementById("easter-eggs").requestSubmit();
  })()`);
  await waitFor(`document.getElementById("eg-state").textContent.includes("unconfirmed")`,"unconfirmed interaction save");
  assert.equal(await evaluate(`document.getElementById("save-easter-eggs").disabled`),true);
  await evaluate(`managerTest.refresh()`);
  assert.equal(await evaluate(`document.getElementById("eg-enabled").checked`),true);
  assert.equal(await evaluate(`document.getElementById("save-easter-eggs").disabled`),false);
  report.checks.push("Universal Easter egg settings default off, explain restart/no-load semantics, preserve unsaved edits, save exact booleans and inspect unconfirmed writes without replay; individual surprises remain collapsed.");
  await evaluate(`(async()=>{
    managerTest.heads.push(
      {session:"retained-exited",state:"unavailable",exited:true,ready:false,owned:false,
        error:"Fixture owner unavailable.",controls:[]},
      {session:"retained-unknown",state:"unavailable",exited:false,ready:false,owned:false,controls:[]});
    await managerTest.refresh();
  })()`);
  assert.deepEqual(await evaluate(`[...document.querySelectorAll("#sessions>button")].map(b=>b.dataset.session)`),["qual-a","qual-b"]);
  assert.equal(await evaluate(`document.getElementById("session-count").textContent`),"2");
  assert.equal(await evaluate(`document.getElementById("inactive-count").textContent`),"2");
  assert.equal(await evaluate(`document.getElementById("inactive-heads").open`),false);
  assert.match(await evaluate(`document.querySelector('#inactive-sessions [data-session="retained-exited"]').textContent`),/owner exited/);
  assert.match(await evaluate(`document.querySelector('#inactive-sessions [data-session="retained-unknown"]').textContent`),/owner not confirmed/);
  await evaluate(`(async()=>{
    document.querySelector("#inactive-heads summary").click();
    window.retainedButton=document.querySelector('#inactive-sessions [data-session="retained-exited"]');
    retainedButton.click();await managerTest.refresh();
  })()`);
  assert.equal(await evaluate(`document.getElementById("heading").textContent`),"retained-exited");
  assert.match(await evaluate(`document.getElementById("status").textContent`),/Fixture owner unavailable/);
  assert.equal(await evaluate(`document.getElementById("close").disabled`),true);
  assert.equal(await evaluate(`document.getElementById("inactive-heads").open`),true);
  await capture("manager-inactive-records.png");
  await evaluate(`(async()=>{
    Object.assign(managerTest.heads.find(h=>h.session==="retained-exited"),{ready:true,state:"idle"});
    await managerTest.refresh();
  })()`);
  assert.equal(await evaluate(`document.querySelector('#sessions [data-session="retained-exited"]')===retainedButton`),true);
  assert.equal(await evaluate(`document.getElementById("session-count").textContent`),"3");
  await evaluate(`(async()=>{
    Object.assign(managerTest.heads.find(h=>h.session==="retained-exited"),{ready:false,state:"unavailable"});
    window.currentTestHeads=managerTest.heads.splice(0,2);await managerTest.refresh();
  })()`);
  assert.equal(await evaluate(`document.querySelector('#inactive-sessions [data-session="retained-exited"]')===retainedButton`),true);
  assert.equal(await evaluate(`document.getElementById("session-count").textContent`),"0");
  assert.equal(await evaluate(`document.getElementById("empty-sessions").textContent`),"No active heads. Retained unavailable records are below.");
  assert.equal(await evaluate(`managerTest.calls.some(c=>["create","close","settings","configure"].includes(c.action))`),false);
  await evaluate(`(async()=>{
    managerTest.heads.splice(0,managerTest.heads.length,...currentTestHeads);
    managerTest.choose(null);await managerTest.refresh();
  })()`);
  assert.equal(await evaluate(`document.getElementById("inactive-heads").hidden`),true);
  report.checks.push("Unavailable records are collapsed separately with independent counts and honest owner labels; inspection retains diagnostics, ready transitions reuse rows and no mutation is sent.");
  await evaluate(`(async()=>{
    const head=managerTest.heads[0];head.ready=false;head.state="starting";
    managerTest.choose(head.session);await managerTest.refresh();
  })()`);
  assert.equal(await evaluate(`Boolean(document.getElementById("close").closest(".studio-heading"))`),true);
  assert.equal(await evaluate(`document.getElementById("close").getClientRects().length`),1);
  assert.equal(await evaluate(`document.getElementById("close").disabled`),true);
  assert.equal(await evaluate(`(()=>{
    const button=document.getElementById("close").getBoundingClientRect();
    const heading=document.getElementById("heading").getBoundingClientRect();
    return button.top>=0&&button.bottom<innerHeight&&button.left>heading.right;
  })()`),true);
  assert.equal(await evaluate(`Boolean(document.querySelector('#sessions [data-session="qual-a"]'))`),true);
  assert.equal(await evaluate(`document.getElementById("inactive-heads").hidden`),true);
  await capture("manager-starting-close.png");
  await evaluate(`(async()=>{
    const head=managerTest.heads[0];head.ready=true;head.state="idle";await managerTest.refresh();
  })()`);
  assert.equal(await evaluate(`document.getElementById("close").disabled`),false);
  report.checks.push("One Close action sits beside the selected head name in the initial workspace viewport, including startup; creation hides it and readiness still gates unsafe mutations.");
  await evaluate(`managerTest.choose(null)`);
  assert.equal(await evaluate(`document.getElementById("spotify-duck-value").textContent`),"10%");
  await evaluate(`const percent=document.getElementById("spotify-duck-percent");
    percent.value="23";percent.dispatchEvent(new Event("input"));
    managerTest.refresh()`);
  assert.equal(await evaluate(`document.getElementById("spotify-duck-percent").value`),"23");
  await evaluate(`document.getElementById("global-audio").requestSubmit()`);
  await waitFor(`document.getElementById("global-audio-state").textContent.startsWith("Saved")`,"global audio save");
  assert.deepEqual(await evaluate(`managerTest.calls.filter(call=>call.action==="global-audio"&&call.settings)`),
    [{action:"global-audio",settings:{spotifyDuckingPercent:23}}]);
  assert.equal(await evaluate(`document.getElementById("spotify-duck-percent").closest("#controls")===null`),true);
  report.checks.push("One saved universal Spotify percentage works with no selected head; polling preserves its draft.");
  await evaluate(`managerTest.choose("qual-a");managerTest.refresh()`);
  assert.deepEqual((await rows("controls")).map(row=>row.label),["voice","presentation","volume"]);
  const readonly=await rows("readonly-controls");
  assert.deepEqual(readonly.map(row=>row.label),["Session name","Head variant","Performance-only mode","Mouth transparency","framing"]);
  assert.equal(readonly[0].value,"qual-a");assert.equal(readonly[1].value,"Original Claire");
  assert(readonly.slice(0,4).every(row=>row.readonly&&row.hint.startsWith("Set at creation.")));
  assert.equal(readonly[2].value,"Off (normal head)");
  assert.equal(readonly[3].value,"Off (original opaque mouth)");
  assert(readonly[4].disabled&&readonly[4].hint.startsWith("Currently unavailable"));
  assert.equal(await evaluate(`document.querySelector("#error").textContent`),"");
  report.checks.push("Two sections separate enabled controls, immutable name/model and explicitly temporary unavailable controls.");
  await evaluate(`const volume=[...document.querySelectorAll("#controls label")].find(label=>
    label.querySelector("span").textContent==="volume").querySelector("input");
    volume.focus();managerTest.heads[0].ready=false;managerTest.refresh()`);
  assert.equal((await rows("controls")).length,0);
  assert.equal(await evaluate(`document.getElementById("no-editable").hidden`),false);
  assert((await rows("readonly-controls")).slice(4).every(row=>row.disabled));
  await evaluate(`managerTest.heads[0].ready=true;managerTest.refresh()`);
  assert.equal((await rows("controls")).length,3);
  report.checks.push("Readiness changes regroup controls even with an input focused; ready state restores editable controls.");
  for(const [mode,editableCount] of [["polygon",4],["facemesh",3]]){
    await evaluate(`{const input=[...document.querySelectorAll("#controls label")].find(label=>
      label.querySelector("span").textContent==="presentation").querySelector("select");
      input.value=${JSON.stringify(mode)};input.dispatchEvent(new Event("change",{bubbles:true}));}`);
    await waitFor(`document.querySelectorAll("#controls>label").length===${editableCount}`,"mode regrouping");
    assert.equal((await rows("readonly-controls")).length,8-editableCount);
  }
  assert.deepEqual(await evaluate(`managerTest.calls.filter(call=>call.action==="settings").map(
    call=>({session:call.session,settings:call.settings}))`),[
      {session:"qual-a",settings:{presentation:"polygon"}},
      {session:"qual-a",settings:{presentation:"facemesh"}}]);
  report.checks.push("Actual change events forward one selected-head setting; disabled controls move out/in without duplication.");
  await evaluate(`document.querySelector("#controls input").focus();
    managerTest.choose("qual-b");managerTest.refresh()`);
  assert.equal((await rows("readonly-controls"))[0].value,"qual-b");
  assert.equal((await rows("readonly-controls"))[1].value,"Native MPFB");
  assert.equal(await evaluate(`document.getElementById("controls").dataset.session`),"qual-b");
  assert.equal(await evaluate(`document.getElementById("error").textContent`),"");
  await evaluate("managerTest.stop()");
  await evaluate(`managerTest.choose("qual-a");
    const sessionButton=document.querySelector('[data-session="qual-a"]');
    sessionButton.focus();window.focusedSessionButton=sessionButton;managerTest.refresh()`);
  assert.equal(await evaluate(`document.activeElement===focusedSessionButton&&
    document.querySelector('[data-session="qual-a"]')===focusedSessionButton`),true);
  report.checks.push("Polling preserves the actual keyed session button and its keyboard focus.");
  await evaluate(`document.getElementById("sentence").value="A draft";
    document.getElementById("voice-only").checked=true;
    document.getElementById("mesh-hex").value="invalid";
    document.getElementById("mesh-hex").dispatchEvent(new Event("input"));
    managerTest.choose("qual-b");document.getElementById("sentence").value="B draft";
    managerTest.choose("qual-a");managerTest.refresh()`);
  assert.deepEqual(await evaluate(`({text:document.getElementById("sentence").value,
    voice:document.getElementById("voice-only").checked,color:document.getElementById("mesh-hex").value})`),
    {text:"A draft",voice:true,color:"invalid"});
  await evaluate(`managerTest.transport.hold="say";document.getElementById("speech").requestSubmit();
    document.getElementById("speech").requestSubmit();
    document.getElementById("sentence").value="New text during request";managerTest.choose("qual-b");
    managerTest.transport.release()`);
  await waitFor(`!document.getElementById("speak").disabled`,"speech acknowledgement on another head");
  assert.equal(await evaluate(`document.getElementById("sentence").value`),"B draft");
  await evaluate(`managerTest.choose("qual-a")`);
  assert.equal(await evaluate(`document.getElementById("sentence").value`),"New text during request");
  assert.equal(await evaluate(`managerTest.calls.filter(call=>call.action==="say").length`),1);
  report.checks.push("Per-head text, voice-only and invalid color drafts survive polling/selection; a pending speech acknowledgement cannot erase newer or another head's text; duplicate submission is gated.");
  await evaluate(`(async()=>{managerTest.heads[0].state="idle";await managerTest.refresh();
    document.getElementById("mesh-hex").value="#00FF88";
    document.getElementById("mesh-hex").dispatchEvent(new Event("input"));
    managerTest.transport.hold="list";window.oldPoll=managerTest.refresh();})()`);
  await waitFor(`typeof managerTest.transport.release==="function"`,"old inventory request");
  await evaluate(`document.getElementById("save-colors").click()`);
  await waitFor(`!document.getElementById("save-colors").disabled`,"confirmed appearance");
  await evaluate(`(async()=>{managerTest.transport.release();await window.oldPoll;})()`);
  assert.equal(await evaluate(`document.getElementById("mesh-hex").value`),"#00FF88");
  assert.equal(await evaluate(`document.getElementById("color-state").textContent`),"Confirmed appearance");
  await evaluate(`managerTest.transport.reject="configure";
    document.getElementById("mesh-hex").value="#F08020";
    document.getElementById("mesh-hex").dispatchEvent(new Event("input"));
    document.getElementById("save-colors").click()`);
  await waitFor(`document.getElementById("error").textContent.includes("Fixture rejected")`,"visible action failure");
  assert.equal(await evaluate(`document.getElementById("color-state").textContent`),"Unapplied changes");
  report.checks.push("An obsolete in-flight inventory cannot overwrite newly confirmed colors; a failed action remains explicit and keeps the unapplied draft.");
  await evaluate(`(async()=>{managerTest.transport.offline=true;await managerTest.refresh();})()`);
  assert.equal(await evaluate(`document.getElementById("connection").dataset.state`),"stale");
  assert.equal(await evaluate(`document.getElementById("speak").disabled`),true);
  assert.equal(await evaluate(`document.getElementById("close").disabled`),true);
  assert.equal(await evaluate(`document.getElementById("readonly-controls").textContent.includes("refresh the manager connection")`),true);
  assert.equal(await evaluate(`document.getElementById("mesh-hex").value`),"#F08020");
  await evaluate(`(async()=>{managerTest.transport.offline=false;await managerTest.refresh();})()`);
  assert.equal(await evaluate(`document.getElementById("connection").dataset.state`),"online");
  assert.equal(await evaluate(`document.getElementById("speak").disabled`),false);
  await evaluate(`managerTest.choose(null);document.getElementById("name").value="qual-new";
    document.getElementById("model").value="akari";
    managerTest.transport.hold="create";document.getElementById("create").requestSubmit();
    document.getElementById("create").requestSubmit()`);
  assert.equal(await evaluate(`document.getElementById("create-head").disabled`),true);
  await evaluate(`managerTest.transport.release()`);
  await waitFor(`document.getElementById("heading").textContent==="qual-new"`,"new selected head");
  assert.equal(await evaluate(`managerTest.calls.filter(call=>call.action==="create").length`),1);
  assert.equal(await evaluate(`managerTest.calls.find(call=>call.action==="create").model`),"akari");
  report.checks.push("The discovered Akari catalog option reaches normal head creation without changing its model ID.");
  assert.equal(await evaluate(`managerTest.calls.find(call=>call.action==="create").performanceMode`),undefined);
  assert.equal(await evaluate(`document.getElementById("create-performance").checked`),false);
  assert.equal(await evaluate(`managerTest.calls.find(call=>call.action==="create").mouthTransparency`),undefined);
  assert.equal(await evaluate(`document.getElementById("create-mouth-transparency").checked`),false);
  await evaluate(`managerTest.choose(null);document.getElementById("name").value="qual-performance";
    document.getElementById("create-performance").checked=true;document.getElementById("create").requestSubmit()`);
  await waitFor(`document.getElementById("heading").textContent==="qual-performance"`,"opted-in head");
  assert.equal(await evaluate(`managerTest.calls.filter(call=>call.action==="create").at(-1).performanceMode`),true);
  assert.equal(await evaluate(`document.getElementById("create-performance").checked`),false);
  assert.equal((await rows("readonly-controls"))[2].value,"On");
  await evaluate(`managerTest.choose(null);document.getElementById("name").value="qual-transparent";
    document.getElementById("model").value="random";
    document.getElementById("create-mouth-transparency").checked=true;document.getElementById("create").requestSubmit()`);
  await waitFor(`document.getElementById("heading").textContent==="qual-transparent"`,"transparent-mouth opt-in head");
  assert.equal(await evaluate(`managerTest.calls.filter(call=>call.action==="create").at(-1).mouthTransparency`),true);
  assert.equal(await evaluate(`managerTest.calls.filter(call=>call.action==="create").at(-1).model`),"random");
  assert.equal(await evaluate(`managerTest.heads.find(head=>head.session==="qual-transparent").appearance.model`),"mpfb");
  report.checks.push("New-head selection defaults to Random, preserves explicit Akari, and uses the server's resolved concrete model without a browser-side redraw.");
  assert.equal(await evaluate(`document.getElementById("create-mouth-transparency").checked`),false);
  assert.equal((await rows("readonly-controls"))[3].value,"On (wide openings only)");
  report.checks.push("Mouth transparency defaults off, forwards only explicit creation opt-in, shows immutable status and resets off.");
  report.checks.push("Unchecked creation is normal; explicit opt-in is forwarded, shown read-only, and resets off for the next new head.");
  report.checks.push("Stale connections disable mutations, preserve drafts and recover explicitly; duplicate head creation is gated while pending.");
  await evaluate(`(async()=>{managerTest.choose("qual-a");
    document.getElementById("sentence").value="Retired head draft";
    document.getElementById("voice-only").checked=true;
    document.getElementById("mesh-hex").value="#ABCDEF";
    document.getElementById("mesh-hex").dispatchEvent(new Event("input"));
    managerTest.choose("qual-b");
    const index=managerTest.heads.findIndex(head=>head.session==="qual-a");
    const removed=managerTest.heads.splice(index,1)[0];await managerTest.refresh();
    managerTest.heads.push(removed);await managerTest.refresh();managerTest.choose("qual-a");
  })()`);
  assert.deepEqual(await evaluate(`({text:document.getElementById("sentence").value,
    voice:document.getElementById("voice-only").checked,color:document.getElementById("mesh-hex").value})`),
    {text:"",voice:false,color:"#00FF88"});
  report.checks.push("An authoritative inventory removes an unselected retired head's draft; reusing its name cannot inherit old speech, voice-only or unapplied colors.");
  await evaluate(`(async()=>{managerTest.choose("qual-b");await managerTest.refresh();window.scrollTo(0,0);})()`);
  await evaluate(`(async()=>{
    managerTest.heads.find(head=>head.session==="qual-b").sharing={clients:2,queued:1,error:null};
    await managerTest.refresh();
    window.sharedCallsBefore=managerTest.calls.length;
    document.getElementById("speech").dispatchEvent(new Event("submit",{cancelable:true}));
    document.getElementById("cancel").dispatchEvent(new Event("click"));
    window.confirm=message=>{window.sharedClosePrompt=message;return false;};
    document.getElementById("close").click();
  })()`);
  assert.equal(await evaluate(`document.getElementById("speak").disabled&&document.getElementById("cancel").disabled`),true);
  assert.equal(await evaluate(`managerTest.calls.length===sharedCallsBefore`),true);
  assert.match(await evaluate(`document.getElementById("status").textContent`),/Shared by 2 chats; 1 queued/);
  assert.match(await evaluate(`window.sharedClosePrompt`),/every joined chat/);
  await evaluate(`(async()=>{
    managerTest.choices.push({choice:"choice-fixture",client:"a".repeat(32),secondsRemaining:120});
    await managerTest.refresh();
    const select=document.querySelector("#head-choices select");select.value="qual-b";
    await managerTest.refresh();
    if(document.querySelector("#head-choices select")!==select||select.value!=="qual-b")
      throw new Error("Polling replaced or reset the user's head choice.");
  })()`);
  assert.equal(await evaluate(`document.querySelector("#head-choices").hidden`),false);
  assert.match(await evaluate(`document.querySelector("#head-choices p").textContent`),/120s/);
  await capture("manager-shared.png");
  await evaluate(`document.querySelector("#head-choices button").click()`);
  await new Promise(resolve=>setTimeout(resolve,80));
  assert.equal(await evaluate(`managerTest.calls.filter(call=>call.action==="choose").at(-1).session`),"qual-b");
  assert.equal(await evaluate(`document.querySelector("#head-choices").hidden`),true);
  report.checks.push("Timed head choice lists named heads, preserves selection during polling, and forwards the user's explicit assignment.");
  report.checks.push("Shared card exposes membership/queue; ordinary speech/Stop cannot bypass ownership, and declining all-chat Close sends nothing.");
  await evaluate(`delete managerTest.heads.find(head=>head.session==="qual-b").sharing;managerTest.refresh()`);
  await capture("manager-workspace.png");
  await evaluate(`document.getElementById("selected").scrollIntoView()`);
  await capture("manager-controls.png");
  report.checks.push("Selecting another head replaces focused controls and immutable identity, even with an identical runtime schema.");
  assert.equal(await evaluate(`managerTest.calls.some(call=>call.action==="performance")`),false);
  window.setContentSize(1280,1000);
  await evaluate(`managerTest.stop();document.getElementById("performance").click();window.scrollTo(0,0);`);
  await waitFor(`document.querySelectorAll(".performance-card").length===2+managerTest.heads.length`,"resource cards");
  await waitFor(`document.querySelectorAll(".head-still:not([hidden])").length===managerTest.heads.length`,"head stills");
  assert.equal(await evaluate(`document.getElementById("workspace").hidden`),true);
  assert.match(await evaluate(`document.querySelector('[data-key="head:qual-a"] .resource-stats').textContent`),/Warming up/);
  assert.equal(await evaluate(`document.querySelectorAll(".resource-chart").length`),8*(2+await evaluate("managerTest.heads.length")));
  assert.equal(await evaluate(`[...document.querySelectorAll(".resource-chart")].every(button=>
    button.getClientRects().length>0&&!button.closest("details"))`),true);
  assert.equal(await evaluate(`[...document.querySelectorAll(".resource-chart")].every(button=>{
    const y=button.querySelector(".chart-y-label"),x=button.querySelector(".chart-x-label");
    const units={cpuPercent:"% of whole machine",workingSetBytes:"bytes",privateBytes:"bytes",
      readBytesPerSecond:"bytes/s",writeBytesPerSecond:"bytes/s",processCount:"count",threads:"count",handles:"count"};
    return y.textContent.startsWith("Y (vertical): ")&&y.textContent.includes(units[button.dataset.field])&&
      x.textContent.includes("X (horizontal): Time before latest sample (seconds)")&&
      Number.parseFloat(getComputedStyle(x).fontSize)>=12&&
      [...button.querySelectorAll(".chart-x-tick")].map(node=>node.textContent).join(",")==="120 s,60 s,0 s";
  })`),true);
  assert.deepEqual(await evaluate(`[...document.querySelector('[data-field="processCount"]').querySelectorAll(".chart-y-tick")].map(node=>node.textContent)`),["1","0"]);
  await evaluate(`window.performanceCard=document.querySelector('[data-key="head:qual-b"]');
    performanceCard.querySelector("details").open=true;performanceCard.querySelector("summary").focus();managerTest.refreshPerformance();`);
  await waitFor(`document.getElementById("performance-state").textContent.startsWith("Sampled")`,"resource refresh");
  assert.equal(await evaluate(`performanceCard.querySelector("details").open&&document.activeElement===performanceCard.querySelector("summary")`),true);
  assert.match(await evaluate(`performanceCard.querySelector(".resource-details").textContent`),/Private commit/);
  assert.match(await evaluate(`performanceCard.querySelector(".resource-details").textContent`),/GPU \/ VRAMUnavailable/);
  assert.equal(await evaluate(`performanceCard.querySelectorAll("tbody tr").length`),1);
  await evaluate(`window.cpuGraph=performanceCard.querySelector('[data-field="cpuPercent"]');
    cpuGraph.focus();cpuGraph.click();`);
  assert.equal(await evaluate(`document.getElementById("resource-dialog").open`),true);
  assert.match(await evaluate(`document.getElementById("resource-dialog-title").textContent`),/qual-b.*CPU/);
  assert.match(await evaluate(`document.querySelector(".resource-expanded-plot svg").getAttribute("aria-label")`),/X axis: time, 120 to 0 seconds before the latest confirmed sample; Y axis: CPU \(% of whole machine\), zero to/);
  assert.match(await evaluate(`document.querySelector(".resource-expanded-plot .chart-y-label").textContent`),/Y \(vertical\): CPU \(% of whole machine\)/);
  assert.match(await evaluate(`document.querySelector(".resource-expanded-plot .chart-x-label").textContent`),/X \(horizontal\): Time before latest sample \(seconds\)/);
  await evaluate(`managerTest.refreshPerformance()`);
  assert.equal(await evaluate(`document.activeElement===document.querySelector("#resource-dialog button")`),true);
  await capture("manager-performance-expanded.png");
  await window.webContents.sendInputEvent({type:"keyDown",keyCode:"Escape"});
  await window.webContents.sendInputEvent({type:"keyUp",keyCode:"Escape"});
  await waitFor(`!document.getElementById("resource-dialog").open`,"Escape closes expanded graph");
  assert.equal(await evaluate(`document.activeElement===cpuGraph`),true);
  await evaluate(`(async()=>{
    const sample=structuredClone(managerTest.getPerformance()),at=Date.now();
    const row=sample.heads.find(row=>row.name==="qual-b");row.cpuPercent=.4;
    row.history=[{at:at-12000,cpuPercent:.2,privateBytes:100},
      {at:at-10000,cpuPercent:.3,privateBytes:100},
      {at:at-8000,cpuPercent:null,privateBytes:100},
      {at:at,cpuPercent:.4,privateBytes:100}];
    managerTest.histories.clear();managerTest.transport.performance=sample;
    await managerTest.refreshPerformance();
  })()`);
  assert.match(await evaluate(`cpuGraph.querySelector("svg").getAttribute("aria-label")`),/Y axis: CPU \(% of whole machine\), zero to 1.0%/);
  assert.deepEqual(await evaluate(`[...cpuGraph.querySelectorAll(".chart-y-tick")].map(node=>node.textContent)`),["1.0%","0.5%","0.0%"]);
  assert.equal(await evaluate(`(()=>{
    const ticks=[...cpuGraph.querySelectorAll(".chart-x-tick")].map(node=>Number(node.getAttribute("x")));
    const pair=cpuGraph.querySelector(".chart-line").getAttribute("d").match(/[ML]([\\d.]+),/g)
      .map(value=>Number(value.slice(1,-1)));
    const latest=Number(cpuGraph.querySelector(".chart-point").getAttribute("cx"));
    return ticks[1]===(ticks[0]+ticks[2])/2&&Math.abs((pair[1]-pair[0])/(ticks[2]-ticks[0])-2/120)<.0001&&latest===ticks[2];
  })()`),true);
  assert.equal(await evaluate(`cpuGraph.querySelectorAll(".chart-line").length`),2);
  assert.equal(await evaluate(`performanceCard.querySelector('[data-field="workingSetBytes"] .chart-line').getAttribute("d").includes("L")`),false);
  await evaluate(`(async()=>{
    for(let i=0;i<65;i++){
      const sample=managerTest.transport.performance,row=sample.heads.find(row=>row.name==="qual-b");
      row.history=[{at:Date.now()+i*2000,cpuPercent:.4,privateBytes:100}];
      await managerTest.refreshPerformance();
    }
  })()`);
  assert.equal(await evaluate(`managerTest.histories.get("head:qual-b").points.size`),60);
  await evaluate(`(async()=>{
    const row=managerTest.transport.performance.heads.find(row=>row.name==="qual-b");
    row.identity.created++;await managerTest.refreshPerformance();
  })()`);
  assert.equal(await evaluate(`managerTest.histories.get("head:qual-b").points.size`),1);
  await evaluate(`managerTest.transport.performance=null;managerTest.refreshPerformance()`);
  report.checks.push("Eight always-visible metric graphs per resource support adaptive whole-machine CPU scales, true-time gaps, sparse measured RAM history, 60-sample bounds and identity reset. Expanded graphs refresh without losing close focus; Escape returns to the original graph.");
  await evaluate(`window.performanceCalls=managerTest.calls.length;
    managerTest.transport.hidden=true;managerTest.refreshPerformance();`);
  assert.equal(await evaluate(`managerTest.calls.length===performanceCalls`),true);
  await evaluate(`managerTest.transport.hidden=false`);
  await evaluate(`window.scrollTo(0,0)`);
  await capture("manager-performance.png");
  await evaluate(`performanceCard.scrollIntoView()`);
  await capture("manager-performance-details.png");
  window.setContentSize(360,920);
  await evaluate(`performanceCard.scrollIntoView()`);
  assert.equal(await evaluate(`document.documentElement.scrollWidth<=innerWidth`),true);
  await capture("manager-performance-360.png");
  await evaluate(`performanceCard.querySelector('[data-field="workingSetBytes"]').click()`);
  assert.equal(await evaluate(`document.documentElement.scrollWidth<=innerWidth`),true);
  assert.equal(await evaluate(`(()=>{
    const root=document.querySelector(".resource-expanded-plot"),bounds=root.getBoundingClientRect();
    return root.querySelector(".chart-y-label").textContent.includes("Resident RAM (bytes)")&&
      [...root.querySelectorAll(".chart-axis-caption,svg text")].every(node=>{
        const box=node.getBoundingClientRect();return box.left>=bounds.left-1&&box.right<=bounds.right+1;
      })&&[...root.querySelectorAll(".chart-y-tick")].every(node=>/[KMG]?i?B$/.test(node.textContent));
  })()`),true);
  await capture("manager-performance-expanded-360.png");
  report.checks.push("Every metric labels horizontal sample-relative time and vertical quantity/units in readable HTML; positioned unit-bearing ticks, true-time coordinates, whole-machine CPU and discrete one-process scales remain correct in overview and narrow expansion.");
  await evaluate(`document.querySelector("#resource-dialog button").click()`);
  await evaluate(`performanceCard.querySelector("img").dispatchEvent(new Event("error"))`);
  assert.equal(await evaluate(`performanceCard.querySelector("img").hidden`),true);
  assert.match(await evaluate(`performanceCard.querySelector(".resource-details").textContent`),
    /browser could not display the captured image/);
  await evaluate(`window.previewFailureCalls=managerTest.calls.length;managerTest.refreshPerformance()`);
  await waitFor(`document.getElementById("performance-state").textContent.startsWith("Sampled")`,"cached image failure");
  assert.equal(await evaluate(`managerTest.calls.slice(previewFailureCalls).some(
    call=>call.action==="performance-preview")`),false);
  report.checks.push("Image display failures hide the broken still, explain the error and retain the bounded preview cache instead of retrying.");
  await evaluate(`managerTest.transport.offline=true;managerTest.refreshPerformance()`);
  await waitFor(`document.getElementById("performance-state").textContent.startsWith("STALE")`,"stale telemetry");
  await evaluate(`cpuGraph.click()`);
  assert.match(await evaluate(`document.querySelector(".resource-expanded-state").textContent`),/^STALE/);
  assert.equal(await evaluate(`document.querySelectorAll(".performance-card").length===2+managerTest.heads.length`),true);
  await evaluate(`managerTest.transport.offline=false;managerTest.choose("qual-b");`);
  assert.equal(await evaluate(`document.getElementById("performance-view").hidden`),true);
  report.checks.push("Demand-only resource view shows overall/Manager/head still cards, warming CPU, expanded metrics/processes, preserved summary focus, explicit stale samples and a bounded 360px layout.");
  window.setContentSize(560,920);
  assert.equal(await evaluate(`[...document.querySelectorAll(".control-section")].every(
    section=>section.scrollWidth<=section.clientWidth)`),true);
  report.checks.push("Both control sections fit the narrow responsive layout without internal horizontal overflow.");
  for(const width of [560,360]){
    window.setContentSize(width,920);
    await evaluate("window.scrollTo(0,0)");
    assert.equal(await evaluate(`document.documentElement.scrollWidth<=innerWidth`),true);
    await capture(`manager-${width}.png`);
  }
  window.setContentSize(1280,1000);
  await evaluate(`(async()=>{
    const head=managerTest.heads.find(head=>head.session==="qual-b");
    head.controls.push(
      {id:"eye-glow-strength",label:"Eye glow",type:"range",value:"0",min:"0",max:"200",step:"1"},
      {id:"eye-glow-opacity",label:"Eye transparency",type:"select-one",value:"follow",
        options:[{label:"Follow head transparency",value:"follow"},{label:"Ignore head transparency",value:"ignore"}]},
      {id:"brow-preset",label:"Eyebrow style",type:"select-one",value:"original",
        options:[{label:"Original",value:"original"},{label:"Bold straight",value:"bold"}]});
    await managerTest.refresh();
  })()`);
  assert.deepEqual((await rows("appearance-controls")).map(row=>row.label),
    ["Eye glow: 0% (normal)","Eye transparency","Eyebrow style"]);
  assert.equal(await evaluate(`document.querySelector("#appearance-controls").closest("details").id`),"appearance-panel");
  await evaluate(`(async()=>{
    window.glowInput=document.querySelector("#appearance-controls input");
    glowInput.focus();glowInput.value="175";glowInput.dispatchEvent(new Event("input"));
    await managerTest.refresh();
  })()`);
  assert.equal(await evaluate(`document.querySelector("#appearance-controls input")===glowInput&&glowInput.value==="175"`),true);
  await evaluate(`glowInput.dispatchEvent(new Event("change"))`);
  await waitFor(`managerTest.heads.find(head=>head.session==="qual-b").controls.find(c=>c.id==="eye-glow-strength").value==="175"`,"glow save");
  await waitFor(`document.querySelector("#appearance-controls span").textContent==="Eye glow: 175%"`,"confirmed glow label");
  await evaluate(`{
    const select=document.querySelector("#appearance-controls select");
    select.value="ignore";select.dispatchEvent(new Event("change"));
  }`);
  await waitFor(`managerTest.heads.find(head=>head.session==="qual-b").controls.find(c=>c.id==="eye-glow-opacity").value==="ignore"`,"opacity policy save");
  assert.deepEqual(await evaluate(`managerTest.calls.filter(call=>call.action==="settings"&&
    Object.keys(call.settings).some(id=>id.startsWith("eye-glow"))).map(call=>call.settings)`),
    [{"eye-glow-strength":"175"},{"eye-glow-opacity":"ignore"}]);
  await evaluate(`document.getElementById("appearance-panel").scrollIntoView()`);
  await capture("manager-appearance.png");
  window.setContentSize(360,920);
  assert.equal(await evaluate(`document.documentElement.scrollWidth<=innerWidth`),true);
  await evaluate(`managerTest.choose(null)`);
  assert.equal((await rows("appearance-controls")).length,0);
  report.checks.push("Appearance contains live 0-200% glow, follow/ignore and brows; polling preserves focused drafts, each change sends one selected-head mutation, and no stale controls remain on creation.");
  assert.equal(await evaluate(`document.getElementById("close").getClientRects().length`),0);
  await evaluate(`(async()=>{
    window.longHeadName="A".repeat(48);
    managerTest.heads.push({session:longHeadName,ready:true,state:"idle",
      appearance:{model:"claire",colors:{}},controls:[]});
    managerTest.choose(longHeadName);await managerTest.refresh();
    document.querySelector(".studio-heading").scrollIntoView();
  })()`);
  assert.equal(await evaluate(`(()=>{
    const button=document.getElementById("close").getBoundingClientRect();
    const heading=document.getElementById("heading").getBoundingClientRect();
    return document.documentElement.scrollWidth<=innerWidth&&button.left>=0&&button.right<=innerWidth&&
      button.top>=0&&button.bottom<=innerHeight&&heading.right<=button.left;
  })()`),true);
  await capture("manager-narrow-close.png");
  report.checks.push("At 360px, a long selected name wraps without overlapping or pushing Close outside the first workspace viewport.");
  await evaluate(`(async()=>{
    managerTest.heads.splice(managerTest.heads.findIndex(head=>head.session===longHeadName),1);
    const head=managerTest.heads.find(head=>head.session==="qual-a");
    head.sharing={clients:2,queued:0};managerTest.choose(head.session);await managerTest.refresh();
    window.confirm=message=>{window.sharedClosePrompt=message;return true;};
    managerTest.transport.reject="close";document.getElementById("close").click();
  })()`);
  await waitFor(`document.getElementById("error").textContent.includes("Fixture rejected")&&
    !document.getElementById("close").disabled`,"explicit close failure");
  assert.equal(await evaluate(`document.getElementById("heading").textContent`),"qual-a");
  assert.equal(await evaluate(`managerTest.heads.some(head=>head.session==="qual-a")`),true);
  await evaluate(`managerTest.transport.hold="close";document.getElementById("close").click();
    document.getElementById("close").click();managerTest.choose("qual-b");`);
  assert.equal(await evaluate(`document.getElementById("close").disabled`),true);
  await evaluate(`managerTest.transport.release()`);
  await waitFor(`!document.getElementById("close").disabled`,"selected-head close acknowledgement");
  assert.deepEqual(await evaluate(`managerTest.calls.filter(call=>call.action==="close")`),
    [{action:"close",session:"qual-a"},{action:"close",session:"qual-a"}]);
  assert.match(await evaluate(`window.sharedClosePrompt`),/every joined chat/);
  assert.equal(await evaluate(`managerTest.heads.some(head=>head.session==="qual-a")`),false);
  assert.equal(await evaluate(`document.getElementById("heading").textContent`),"qual-b");
  report.checks.push("Close failure stays visible without removing a head; a separately confirmed retry sends once while pending, retains its original target across selection changes and preserves the other head.");
  await evaluate(`(async()=>{managerTest.heads.splice(0);await managerTest.refresh();})()`);
  assert.equal(await evaluate(`document.getElementById("empty-sessions").textContent`),"No heads yet. Create your first session.");
  await evaluate(`(async()=>{managerTest.transport.offline=true;await managerTest.refresh();})()`);
  assert.equal(await evaluate(`document.getElementById("empty-sessions").textContent`),"Session inventory unavailable. Refresh to retry.");
  report.checks.push("360/560px workspaces do not overflow; successful empty inventory is visibly distinct from unavailable inventory.");
  window.destroy();
  await fs.writeFile(path.join(output,"controls-report.json"),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));app.quit();
}).catch(async error=>{
  report.error=error.stack;
  await fs.mkdir(output,{recursive:true});
  await fs.writeFile(path.join(output,"controls-report.json"),JSON.stringify(report,null,2));
  console.error(error.stack);app.exit(1);
});
