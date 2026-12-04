const $ = id => document.getElementById(id);
const token = location.hash.slice(1), keys = ["mesh","eyes","hair","lips","eyebrows"];
const defaults = {mesh:"#4DE8DB",eyes:"#FF0406",hair:"#331B0F",lips:"#A83252",eyebrows:"#21150F"};
let selected = null, sessions = [], polling = false, refreshAgain = false, editingColors = false, controlSignature = "";
let connection = "loading", errorKind = "", stopped = false;
let revision = 0, timer;
let globalAudioSupported = false, globalAudioEditing = false, globalAudioLoaded = false;
let performanceOpen=false, performanceBusy=false, performanceEpoch=0, performanceData=null, previewsBusy=false;
const previewCache=new Map();
const drafts = new Map(), pending = new Set();
function globalAudioConfirmed(result) {
  const percent = result.audioSettings?.spotifyDuckingPercent;
  if (!Number.isInteger(percent) || percent < 0 || percent > 100)
    throw new Error("Manager returned an invalid universal Spotify volume; inspect before saving.");
  $("spotify-duck-percent").value = String(percent);
  $("spotify-duck-value").textContent = `${percent}%`;
  $("global-audio-state").textContent = "Saved for all heads, including after restart.";
  globalAudioLoaded = true; globalAudioEditing = false;
}
async function refreshGlobalAudio() {
  if (!globalAudioSupported || globalAudioEditing || pending.has("save-global-audio")) return;
  try { globalAudioConfirmed(await request({action:"global-audio"})); }
  catch(error) {
    globalAudioLoaded = false;
    $("spotify-duck-value").textContent = "Unconfirmed";
    $("global-audio-state").textContent = error.message || String(error);
  }
}
function showHeadChoices(choices) {
  const root=$("head-choices");
  root.hidden=choices.length===0;
  const existing=new Map([...root.children].map(row=>[row.dataset.choice,row]));
  for(const entry of choices) {
    let row=existing.get(entry.choice);
    if(!row) {
      row=document.createElement("div");row.dataset.choice=entry.choice;
      const title=document.createElement("p"), select=document.createElement("select"), button=document.createElement("button");
      select.setAttribute("aria-label",`Head for chat ${entry.client.slice(0,8)}`);
      button.type="button";button.textContent="Use this head";
      button.addEventListener("click",async()=>{
        if(row.dataset.busy==="true")return;
        row.dataset.busy="true";
        button.disabled=true;
        try {await request({action:"choose",choice:entry.choice,session:select.value||null});revision++;await refresh();}
        catch(error){fail(error);}
        finally{row.dataset.busy="false";await refresh();}
      });
      row.append(title,select,button);root.append(row);
    }
    row.children[0].textContent=`Chat ${entry.client.slice(0,8)}: choose a head. A new one is created in ${entry.secondsRemaining}s without a choice.`;
    const select=row.children[1], signature=JSON.stringify(sessions.map(head=>[head.session,head.state]));
    if(select.dataset.heads!==signature) {
      const previous=select.value;
      select.replaceChildren(new Option("Create a new head",""));
      for(const head of sessions)select.add(new Option(`${head.session} (${head.state})`,head.session));
      if([...select.options].some(option=>option.value===previous))select.value=previous;
      select.dataset.heads=signature;
    }
    row.children[2].disabled=row.dataset.busy==="true"||entry.secondsRemaining<=0||connection!=="online";
    existing.delete(entry.choice);
  }
  for(const row of existing.values())row.remove();
}
function fail(error, kind = "action") { errorKind = kind; $("error").textContent = error.message || String(error); }
function rememberDraft() {
  drafts.set(selected, {text:$("sentence").value, voiceOnly:$("voice-only").checked,
    colors:Object.fromEntries(keys.map(key=>[key,$(key+"-hex").value])), editingColors});
}
function sameColors(a, b) { return keys.every(key=>a[key]===b[key]); }
function confirmed(name, value) {
  revision++;
  sessions=sessions.map(session=>session.session===name?{...session,...value,session:name}:session);
}
function colorState() {
  $("color-state").textContent = selected ? (editingColors ? "Unapplied changes" : "Confirmed appearance") : "Applied when you create the head";
}
async function act(id, label, operation) {
  if(pending.has(id))return;
  const button=$(id), original=button.textContent;
  pending.add(id);button.disabled=true;button.textContent=label;$("error").textContent="";
  try { await operation(); }
  catch(error) { fail(error); }
  finally { pending.delete(id);button.textContent=original;display(); }
}
async function request(payload, signal) {
  const response = await fetch("/api/agent", {method:"POST",
    headers:{"Content-Type":"application/json","X-Verona-Token":token}, body:JSON.stringify(payload), signal});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Manager request failed (${response.status}).`);
  return result;
}
for (const key of keys) {
  const label = document.createElement("label"); label.className = "color-row";
  const title = document.createElement("span"); title.textContent = key;
  const row = document.createElement("div"), picker = document.createElement("input"), hex = document.createElement("input");
  picker.type = "color"; picker.id = key+"-picker"; picker.value = defaults[key];
  hex.type = "text"; hex.id = key+"-hex"; hex.placeholder = "original";
  picker.setAttribute("aria-label",`${key} color picker`);
  hex.setAttribute("aria-label",`${key} RGB hex; blank uses original`);
  hex.spellcheck=false;
  hex.pattern = "#?(?:[a-fA-F0-9]{3}|[a-fA-F0-9]{6})|"; hex.maxLength = 7;
  picker.addEventListener("input",()=>{hex.value=picker.value.toUpperCase();editingColors=true;colorState();});
  hex.addEventListener("input",()=>{
    editingColors=true;
    let value=hex.value.replace(/^#/,"");
    if (/^[\da-f]{3}$/i.test(value)) value=[...value].map(c=>c+c).join("");
    if (/^[\da-f]{6}$/i.test(value)) picker.value="#"+value;
    colorState();
  });
  row.append(picker,hex);label.append(title,row);$("palette").append(label);
}
function colors() {
  return Object.fromEntries(keys.map(key=>{
    const input=$(key+"-hex");
    if(!input.checkValidity()) throw new Error(`${key}: enter RGB hex or leave blank for original.`);
    return [key,input.value.trim()||null];
  }));
}
function syncColors(value={}) {
  for(const key of keys) {
    $(key+"-hex").value=value[key]||"";
    let preview=(value[key]||"").replace(/^#/,"");
    if(/^[\da-f]{3}$/i.test(preview))preview=[...preview].map(c=>c+c).join("");
    $(key+"-picker").value=/^[\da-f]{6}$/i.test(preview)?"#"+preview:defaults[key];
  }
}
function showControls(session) {
  const controls=session.controls||[];
  const signature=JSON.stringify([session.session,session.appearance,Boolean(session.ready),controls]);
  const availability=JSON.stringify([Boolean(session.ready),controls.map(spec=>[spec.id,Boolean(spec.disabled)])]);
  const editing=[$("controls"),$("appearance-controls")].some(area=>area.contains(document.activeElement))
    && $("controls").dataset.session===session.session
    && $("controls").dataset.availability===availability;
  if(signature===controlSignature || editing) return;
  controlSignature=signature;
  $("controls").dataset.session=session.session;
  $("controls").dataset.availability=availability;
  $("controls").replaceChildren();$("appearance-controls").replaceChildren();$("readonly-controls").replaceChildren();
  const model=session.appearance?.model;
  const variant=[...$("model").options].find(option=>option.value===model)?.textContent||model||"Unknown";
  for(const [name,value] of [["Session name",session.session],["Head variant",variant],
    ["Performance-only mode",session.appearance?.performanceMode ? "On" : "Off (normal head)"],
    ["Mouth transparency",session.appearance?.mouthTransparency ? "On (wide openings only)" : "Off (original opaque mouth)"]]) {
    const label=document.createElement("label"), title=document.createElement("span");
    const input=document.createElement("input"), hint=document.createElement("small");
    title.textContent=name;input.value=value;input.readOnly=true;
    hint.className="control-hint";hint.textContent="Set at creation. Create a new head to change.";
    label.append(title,input,hint);$("readonly-controls").append(label);
  }
  let editable=0;
  for(const spec of controls) {
    const label=document.createElement("label"), title=document.createElement("span");
    title.textContent=spec.label;
    const input=document.createElement(spec.type==="select-one"?"select":"input");
    if(spec.type==="select-one") for(const item of spec.options) {
      const option=new Option(item.label,item.value);option.disabled=item.disabled;input.add(option);
    } else {input.type=spec.type;if(spec.min)input.min=spec.min;if(spec.max)input.max=spec.max;if(spec.step)input.step=spec.step;}
    if(spec.type==="checkbox")input.checked=spec.value;else input.value=spec.value;
    if(spec.id==="eye-glow-strength") {
      const describe=()=>{title.textContent=`${spec.label}: ${input.value}%${input.value==="0"?" (normal)":""}`;};
      input.addEventListener("input",describe);describe();
    }
    input.disabled=spec.disabled||!session.ready;
    if(!input.disabled) input.addEventListener("change",async()=>{
      const name=selected;input.disabled=true;
      try {confirmed(name,await request({action:"settings",session:name,settings:{[spec.id]:spec.type==="checkbox"?input.checked:input.value}}));controlSignature="";input.blur();await refresh();}
      catch(error){fail(error);controlSignature="";await refresh();}
    });
    label.append(title,input);
    if(input.disabled) {
      const hint=document.createElement("small");hint.className="control-hint";
      hint.textContent=connection!=="online"?"Currently unavailable: refresh the manager connection.":
        session.ready?"Currently unavailable for this head's mode or activity. Not necessarily fixed at creation.":
        "Currently unavailable: this head is not ready.";
      label.append(hint);$("readonly-controls").append(label);
    } else {
      const appearance=spec.id.startsWith("brow-")||spec.id.startsWith("eye-glow");
      $(appearance?"appearance-controls":"controls").append(label);editable++;
    }
  }
  $("no-editable").hidden=editable>0;
}
function display() {
  $("workspace").hidden=performanceOpen;
  $("performance-view").hidden=!performanceOpen;
  $("performance").setAttribute("aria-pressed",String(performanceOpen));
  const existing=new Map([...$("sessions").children].map(button=>[button.dataset.session,button]));
  for(const [index,session] of sessions.entries()) {
    let button=existing.get(session.session);
    if(!button) {
      button=document.createElement("button");button.type="button";button.dataset.session=session.session;
      for(const name of ["session-swatch","session-name","session-meta"]) {
        const span=document.createElement("span");span.className=name;
        if(name==="session-swatch")span.setAttribute("aria-hidden","true");
        button.append(span);
      }
      button.addEventListener("click",()=>choose(session.session));
    }
    const model=session.appearance?.model;
    const variant=[...$("model").options].find(option=>option.value===model)?.textContent||model||"Unknown variant";
    button.querySelector(".session-name").textContent=session.session;
    const sameVoice=session.voice && sessions.some(other=>other.session!==session.session && other.voice===session.voice);
    button.querySelector(".session-meta").textContent=`${variant} / ${session.state}${session.sharing ? ` / shared: ${session.sharing.clients} chats, ${session.sharing.queued} queued` : ""}${session.voice ? ` / ${session.voice}${sameVoice ? " (VOICE CONFLICT: coordinate legacy-head upgrade)" : ""}` : ""}`;
    button.querySelector(".session-swatch").style.backgroundColor=session.appearance?.colors?.mesh||"";
    button.classList.toggle("active",session.session===selected);
    button.setAttribute("aria-pressed",String(session.session===selected));
    if($("sessions").children[index]!==button)$("sessions").insertBefore(button,$("sessions").children[index]||null);
    existing.delete(session.session);
  }
  for(const button of existing.values())button.remove();
  $("session-count").textContent=String(sessions.length);
  $("empty-sessions").hidden=sessions.length>0;
  $("empty-sessions").textContent=connection==="loading"?"Loading sessions...":
    connection==="online"?"No heads yet. Create your first session.":"Session inventory unavailable. Refresh to retry.";
  $("connection").dataset.state=connection;
  $("connection").textContent=connection==="online"?"Local manager connected":
    connection==="stale"?"Refresh failed. Showing last confirmed state.":
    connection==="closed"?"Manager is closing.":"Connecting to local manager...";
  const session=sessions.find(item=>item.session===selected);
  $("create").hidden=Boolean(selected);$("selected").hidden=!session;
  $("head-settings").hidden=!session;
  $("close").hidden=!session;
  $("heading").textContent=session?session.session:"Create a head";
  $("status").textContent=stopped?"Closing manager-owned heads. This page can now be closed.":
    session?`${session.state}${session.error?": "+session.error:""}${session.sharing ? ` / Shared by ${session.sharing.clients} chats; ${session.sharing.queued} queued. Speech/Stop use shared-client CLI; settings and Close affect everyone.${session.sharing.error ? " "+session.sharing.error : ""}` : ""}`:"Choose a name, variant and optional colors.";
  const available=connection==="online"&&!stopped;
  const audioAvailable=available&&globalAudioSupported&&globalAudioLoaded&&!pending.has("save-global-audio");
  $("spotify-duck-percent").disabled=!audioAvailable;
  $("save-global-audio").disabled=!audioAvailable;
  if(!available)for(const button of $("head-choices").querySelectorAll("button"))button.disabled=true;
  $("create-head").disabled=!available||pending.has("create-head");
  $("save-colors").disabled=!selected||!session?.ready||!available||pending.has("save-colors");
  $("colors").disabled=Boolean(selected)&&(!session?.ready||!available);
  if(session&&!editingColors)syncColors(session.appearance?.colors);
  if(session)showControls({...session,ready:Boolean(session.ready)&&available});
  else $("appearance-controls").replaceChildren();
  $("speak").disabled=Boolean(session?.sharing)||!available||pending.has("speak")||!session?.ready||["generating","playing","cancelling"].includes(session.state);
  $("cancel").disabled=Boolean(session?.sharing)||pending.has("cancel")||!session?.id||!["generating","playing","cancelling"].includes(session.state);
  $("close").disabled=!available||pending.has("close")||!session?.ready;
  $("refresh").disabled=stopped;
  $("performance").disabled=stopped;
  $("exit").disabled=!available||pending.has("exit");
  $("character-count").textContent=`${$("sentence").value.length} / ${$("sentence").maxLength}`;
  colorState();
}
function choose(name) {
  showPerformance(false);
  if(name===selected)return;
  rememberDraft();selected=name;
  const draft=drafts.get(name);
  editingColors=draft?.editingColors||false;controlSignature="";$("error").textContent="";
  $("sentence").value=draft?.text||"";$("voice-only").checked=draft?.voiceOnly||false;
  syncColors(draft?.colors||{});display();
}
async function refresh() {
  if(stopped)return;
  if(polling){refreshAgain=true;return;}
  polling=true;const started=revision;
  try {
    const result=await request({action:"list"});
    let rows=result.sessions;
    if(stopped)return;
    if(started!==revision){refreshAgain=true;return;}
    if(selected&&!rows.some(session=>session.session===selected)){
      const removed=selected,wasPerformance=performanceOpen;
      choose(null);if(wasPerformance)showPerformance(true);drafts.delete(removed);
    }
    if(selected){
      const name=selected,current=await request({action:"inspect",session:name});
      if(selected===name)rows=rows.map(session=>session.session===name?current:session);
    }
    if(stopped)return;
    if(started!==revision){refreshAgain=true;return;}
    sessions=rows;
    globalAudioSupported=result.globalAudioSettings===1;
    if(!globalAudioSupported) {
      globalAudioLoaded=false;
      $("global-audio-state").textContent="The running Manager needs an authorised upgrade to edit universal audio.";
    }
    const active=new Set(rows.map(session=>session.session));
    for(const name of drafts.keys())if(name!==null&&!active.has(name))drafts.delete(name);
    if(!$("model").options.length)for(const [id,label] of Object.entries(result.models))$("model").add(new Option(label,id));
    connection="online";
    showHeadChoices(result.choices||[]);
    if(errorKind==="refresh"){$("error").textContent="";errorKind="";}
    await refreshGlobalAudio();
    display();
  } catch(error){
    if(!stopped){connection="stale";fail(error,"refresh");display();}
  } finally{
    polling=false;
    if(refreshAgain){refreshAgain=false;await refresh();}
  }
}
$("new").addEventListener("click",()=>{choose(null);$("name").focus();});
$("spotify-duck-percent").addEventListener("input",()=>{
  globalAudioEditing=true;
  $("spotify-duck-value").textContent=`${$("spotify-duck-percent").value}%`;
  $("global-audio-state").textContent="Unsaved change for all heads.";
});
$("global-audio").addEventListener("submit",async event=>{
  event.preventDefault();
  if(!globalAudioSupported||!globalAudioLoaded)return;
  const spotifyDuckingPercent=Number($("spotify-duck-percent").value);
  await act("save-global-audio","Saving...",async()=>{
    try {
      globalAudioConfirmed(await request({action:"global-audio",settings:{spotifyDuckingPercent}}));
    } catch(error) {
      globalAudioLoaded=false;
      $("global-audio-state").textContent="Save unconfirmed. Refresh to inspect before another change.";
      throw error;
    }
  });
});
$("create").addEventListener("submit",async event=>{
  event.preventDefault();
  await act("create-head","Creating head...",async()=>{
    const result=await request({action:"create",session:$("name").value,model:$("model").value,colors:colors(),
      ...($("create-performance").checked ? {performanceMode:true} : {}),
      ...($("create-mouth-transparency").checked ? {mouthTransparency:true} : {})});
    $("create-performance").checked=false;
    $("create-mouth-transparency").checked=false;
    revision++;sessions.push({...result,ready:false});choose(result.session);await refresh();
  });
});
$("save-colors").addEventListener("click",async()=>{
  if(!selected)return;
  const name=selected, submitted=Object.fromEntries(keys.map(key=>[key,$(key+"-hex").value]));
  rememberDraft();
  await act("save-colors","Applying...",async()=>{
    confirmed(name,await request({action:"configure",session:name,colors:colors()}));
    const draft=drafts.get(name);
    if(draft&&sameColors(draft.colors,submitted))draft.editingColors=false;
    if(selected===name&&sameColors(Object.fromEntries(keys.map(key=>[key,$(key+"-hex").value])),submitted))editingColors=false;
    await refresh();
  });
});
$("original-colors").addEventListener("click",async()=>{
  syncColors();editingColors=true;colorState();
  if(selected)$("save-colors").click();
});
$("speech").addEventListener("submit",async event=>{
  event.preventDefault();const session=sessions.find(item=>item.session===selected);
  if(!session||session.sharing)return;
  const values=Object.fromEntries((session.controls||[]).map(control=>[control.id,control.value]));
  const name=selected,text=$("sentence").value,voiceOnly=$("voice-only").checked;
  rememberDraft();
  await act("speak","Sending...",async()=>{
    confirmed(name,await request({action:"say",session:name,text,voice:values.voice||null,
    expression:voiceOnly?"neutral":values.expression||"neutral",
    intensity:Number(values.intensity??.35),gain:Number(values["expression-gain"]??4),
    mode:voiceOnly?"voice":"face"}));
    const draft=drafts.get(name);if(draft?.text===text)draft.text="";
    if(selected===name&&$("sentence").value===text)$("sentence").value="";
    await refresh();
  });
});
$("cancel").addEventListener("click",async()=>{
  const session=sessions.find(item=>item.session===selected);
  if(!session||session.sharing)return;
  await act("cancel","Stopping...",async()=>{confirmed(session.session,await request({action:"cancel",session:session.session,id:session.id}));await refresh();});
});
$("close").addEventListener("click",async()=>{
  const name=selected;
  if(sessions.find(item=>item.session===name)?.sharing
    && !confirm("Close the shared head for every joined chat and cancel its queue?"))return;
  await act("close","Closing...",async()=>{confirmed(name,await request({action:"close",session:name}));await refresh();});
});
$("exit").addEventListener("click",async()=>{
  if(!confirm("Close this manager and all heads it created? External CLI hosts will stay open."))return;
  await act("exit","Exiting...",async()=>{
    await request({action:"shutdown"});stopped=true;connection="closed";clearInterval(timer);
    $("status").textContent="Closing manager-owned heads. This page can now be closed.";
  });
});
$("refresh").addEventListener("click",refresh);
$("sentence").addEventListener("input",()=>{
  $("character-count").textContent=`${$("sentence").value.length} / ${$("sentence").maxLength}`;
});
display();
await refresh();
timer=setInterval(()=>{if(!document.hidden){refresh();if(performanceOpen)refreshPerformance();}},2000);

function showPerformance(open) {
  if(performanceOpen!==open)performanceEpoch++;
  performanceOpen=open;
  $("workspace").hidden=open;$("performance-view").hidden=!open;
  $("performance").setAttribute("aria-pressed",String(open));
  document.querySelector(".skip-link").href=open?"#performance-view":"#workspace";
}
function resourceBytes(value) {
  if(!Number.isFinite(value))return "Unavailable";
  const units=["B","KiB","MiB","GiB"];let unit=0;
  while(value>=1024&&unit<3){value/=1024;unit++;}
  return `${value.toFixed(unit?1:0)} ${units[unit]}`;
}
function resourceCPU(value) {return Number.isFinite(value)?`${value.toFixed(1)}%`:"Warming up / unavailable";}
function resourceChart(history,field,label) {
  const root=document.createElement("figure"),caption=document.createElement("figcaption");
  caption.textContent=label;root.append(caption);
  const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),path=document.createElementNS(ns,"path");
  svg.setAttribute("viewBox","0 0 300 64");svg.setAttribute("role","img");svg.setAttribute("aria-label",label);
  const values=history.filter(point=>Number.isFinite(point[field]));
  const max=field==="cpuPercent"?100:Math.max(1,...values.map(point=>point[field]));
  caption.textContent=`${label} (0-${field==="cpuPercent"?"100%":resourceBytes(max)})`;
  let d="",last=null;
  for(const [index,point] of history.entries()){
    if(!Number.isFinite(point[field])){last=null;continue;}
    const x=history.length>1?index*300/(history.length-1):0,y=60-point[field]/max*56;
    d+=`${last!==null&&point.at-last<6000?"L":"M"}${x.toFixed(1)},${y.toFixed(1)} `;
    last=point.at;
  }
  path.setAttribute("d",d);svg.append(path);root.append(svg);
  if(!values.length){const text=document.createElement("p");text.textContent="Waiting for measurable samples.";root.append(text);}
  return root;
}
function renderPerformance() {
  if(!performanceData)return;
  const root=$("performance-cards"),existing=new Map([...root.children].map(node=>[node.dataset.key,node]));
  const order=$("performance-sort").value;
  const heads=[...performanceData.heads].sort((a,b)=>order==="name"?a.name.localeCompare(b.name):
    (b[order]??-1)-(a[order]??-1)||a.name.localeCompare(b.name));
  const rows=[performanceData.overall,performanceData.manager,...heads];
  for(const [index,row] of rows.entries()){
    let card=existing.get(row.key);
    if(!card){
      card=document.createElement("details");card.className="performance-card";card.dataset.key=row.key;
      card.innerHTML='<summary><img class="head-still" hidden alt=""><span class="resource-title"></span><span class="resource-stats"></span></summary><p class="resource-warning"></p><div class="resource-details"></div>';
      card.addEventListener("toggle",()=>{if(performanceOpen)renderPerformance();});
      card.querySelector("img").addEventListener("error",()=>{
        const preview=previewCache.get(row.key);
        if(preview?.image){
          previewCache.set(row.key,{...preview,image:null,error:"Still unavailable: browser could not display the captured image."});
          renderPerformance();
        }
      });
      root.append(card);
    }
    card.querySelector(".resource-title").textContent=row.key==="overall"?"Overall Verona":
      row.key==="manager"?"Manager and shared support":row.name;
    card.querySelector(".resource-stats").textContent=`CPU ${resourceCPU(row.cpuPercent)} / RAM ${resourceBytes(row.workingSetBytes)}`;
    card.querySelector(".resource-warning").textContent=row.partial?`Partial / unavailable: ${row.errors.join(" ")}`:"";
    const image=card.querySelector("img"),cachedPreview=previewCache.get(row.key);
    const preview=cachedPreview?.identity===JSON.stringify(row.identity)?cachedPreview:null;
    image.hidden=!preview?.image;
    if(preview?.image&&image.getAttribute("src")!==preview.image)image.src=preview.image;
    image.alt=`Still of ${row.name}`;
    if(root.children[index]!==card){
      const focused=card.contains(document.activeElement)?document.activeElement:null;
      root.insertBefore(card,root.children[index]||null);focused?.focus({preventScroll:true});
    }
    existing.delete(row.key);
    const body=card.querySelector(".resource-details");
    if(!card.open){body.replaceChildren();continue;}
    const previousScroll=body.querySelector(".resource-processes");
    const scrollOffset=previousScroll?.scrollLeft||0,scrollFocused=previousScroll===document.activeElement;
    body.replaceChildren();
    if(row.key.startsWith("head:")){
      const state=document.createElement("p");state.className="hint";
      state.textContent=preview?.error|| (preview?.image?
        `Still captured ${new Date(preview.capturedAt).toLocaleTimeString()}; not a live feed.`:"Still not loaded yet.");
      body.append(state);
    }
    const metrics=document.createElement("dl");metrics.className="resource-metrics";
    for(const [label,value] of [
      ["CPU / whole machine",resourceCPU(row.cpuPercent)],["RAM / resident",resourceBytes(row.workingSetBytes)],
      ["Private commit",resourceBytes(row.privateBytes)],["Processes",row.processCount],
      ["Threads",row.threads??"Unavailable"],["Handles",row.handles??"Unavailable"],
      ["I/O read",`${resourceBytes(row.readBytesPerSecond)}/s`],
      ["I/O write",`${resourceBytes(row.writeBytesPerSecond)}/s`],["GPU / VRAM","Unavailable"]]){
      const term=document.createElement("dt"),valueNode=document.createElement("dd");
      term.textContent=label;valueNode.textContent=String(value);metrics.append(term,valueNode);
    }
    body.append(metrics);
    const charts=document.createElement("div");charts.className="resource-charts";
    charts.append(resourceChart(row.history,"cpuPercent","CPU trend / last 60 samples"),
      resourceChart(row.history,"privateBytes","Private commit trend / last 60 samples"));body.append(charts);
    const table=document.createElement("table"),scroll=document.createElement("div");scroll.className="resource-processes";
    const caption=document.createElement("caption");caption.textContent="Included processes (peak RAM is per-process lifetime, not a simultaneous group peak)";
    table.append(caption);
    const heading=document.createElement("tr");
    for(const title of ["Process / PID","CPU","Resident","Private commit","Peak resident","Threads","Handles","Uptime"]){
      const cell=document.createElement("th");cell.scope="col";cell.textContent=title;heading.append(cell);
    }
    const thead=document.createElement("thead");thead.append(heading);table.append(thead);
    const tbody=document.createElement("tbody");
    for(const process of row.processes){
      const tr=document.createElement("tr");
      for(const value of [`${process.name} / ${process.pid}`,resourceCPU(process.cpuPercent),
        resourceBytes(process.workingSetBytes),resourceBytes(process.privateBytes),
        resourceBytes(process.peakWorkingSetBytes),process.threads,process.handles,`${Math.floor(process.uptimeSeconds)}s`]){
        const cell=document.createElement("td");cell.textContent=String(value);tr.append(cell);
      }
      tbody.append(tr);
    }
    table.append(tbody);scroll.append(table);body.append(scroll);
    scroll.scrollLeft=scrollOffset;
    if(scrollFocused)scroll.focus({preventScroll:true});
  }
  for(const card of existing.values())card.remove();
  const active=new Set(heads.map(row=>row.key));
  for(const key of previewCache.keys())if(!active.has(key))previewCache.delete(key);
  $("performance-limits").textContent=performanceData.limits;
}
async function loadPerformancePreviews() {
  if(previewsBusy||!performanceOpen||document.hidden||!performanceData)return;
  previewsBusy=true;const epoch=performanceEpoch;
  try{
    for(const row of performanceData.heads){
      if(!performanceOpen||document.hidden||epoch!==performanceEpoch)break;
      const identity=JSON.stringify(row.identity),previous=previewCache.get(row.key);
      if(!row.identity){
        previewCache.set(row.key,{identity,error:"Still unavailable: verified head owner required.",checkedAt:Date.now()});
        continue;
      }
      if(previous&&previous.identity===identity&&Date.now()-previous.checkedAt<30000)continue;
      try{
        const value=await request({action:"performance-preview",session:row.name},AbortSignal.timeout(7000));
        if(!/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(value.image)||value.image.length>28000)
          throw new Error("Manager returned an invalid head still.");
        previewCache.set(row.key,{...value,identity,checkedAt:Date.now()});
      }catch(error){previewCache.set(row.key,{error:`Still unavailable: ${error.message}`,identity,checkedAt:Date.now()});}
      if(performanceOpen&&epoch===performanceEpoch)renderPerformance();
    }
  }finally{previewsBusy=false;}
}
async function refreshPerformance() {
  if(performanceBusy||!performanceOpen||document.hidden||stopped)return;
  performanceBusy=true;const epoch=performanceEpoch;
  try{
    const data=await request({action:"performance"},AbortSignal.timeout(10000));
    if(!performanceOpen||epoch!==performanceEpoch)return;
    performanceData=data;
    $("performance-error").textContent="";
    $("performance-state").textContent=`Sampled ${new Date(data.sampledAt).toLocaleTimeString()}; ${data.logicalProcessors} logical processors.`;
    renderPerformance();void loadPerformancePreviews();
  }catch(error){
    if(performanceOpen&&epoch===performanceEpoch){
      $("performance-error").textContent=`Usage unavailable: ${error.message}`;
      $("performance-state").textContent=performanceData?
        `STALE: last successful sample ${new Date(performanceData.sampledAt).toLocaleTimeString()}.`:"No resource sample available.";
    }
  }finally{performanceBusy=false;}
}
$("performance").addEventListener("click",()=>{showPerformance(true);void refreshPerformance();});
$("performance-back").addEventListener("click",()=>showPerformance(false));
$("performance-sort").addEventListener("change",renderPerformance);
$("performance-refresh").addEventListener("click",()=>{
  if(performanceBusy||previewsBusy)return;
  previewCache.clear();void refreshPerformance();
});
