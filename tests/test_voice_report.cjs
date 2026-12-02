const {app, BrowserWindow} = require("electron");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const value = prefix => process.argv.find(arg => arg.startsWith(prefix)).slice(prefix.length);
const output = path.resolve(value("--qualification-output="));
const reportFile = path.resolve(value("--voice-report="));
app.setPath("userData", path.resolve(value("--user-data-dir=")));
app.setPath("sessionData", path.resolve(value("--user-data-dir=")));
const report = {checks: [], independentListeningAcceptance: false};
app.whenReady().then(async () => {
  await fs.mkdir(output, {recursive: true});
  const manifest = JSON.parse(await fs.readFile(path.join(path.dirname(reportFile), "manifest.json"), "utf8"));
  const window = new BrowserWindow({show: false, width: 1280, height: 900,
    webPreferences: {sandbox: true, contextIsolation: true, nodeIntegration: false,
      backgroundThrottling: false}});
  window.webContents.setAudioMuted(true);
  await window.loadFile(reportFile);
  const run = script => window.webContents.executeJavaScript(script, true);
  const metadata = await run(`(async()=>{
    const players=[...document.querySelectorAll('audio')],rows=[];
    if(players.some(p=>p.autoplay||!p.paused))throw Error('Unexpected autoplay');
    for(const player of players){
      await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>reject(Error('Media metadata timeout')),5000);
        player.onloadedmetadata=()=>{clearTimeout(timer);resolve();};
        player.onerror=()=>{clearTimeout(timer);reject(Error('Cannot decode '+player.src));};
        player.load();
      });
      rows.push({label:player.getAttribute('aria-label'),duration:player.duration});
    }
    return rows;
  })()`);
  assert.equal(metadata.length, manifest.voices.length);
  for (let index = 0; index < metadata.length; index++) {
    assert(Math.abs(metadata[index].duration - manifest.voices[index].seconds) < .002);
  }
  report.voices = metadata.length;
  report.checks.push("Every exported WAV decodes in actual Chromium; manifest durations match; no initial autoplay.");
  assert.equal(await run(`(async()=>{
    const players=[...document.querySelectorAll('audio')];
    await players[0].play();await players[1].play();
    const exclusive=players[0].paused&&!players[1].paused;
    document.getElementById('stop').click();
    return exclusive&&players.every(p=>p.paused&&p.currentTime===0);
  })()`), true);
  report.checks.push("Muted real media playback enforces one playing voice and Stop resets all players.");
  for (const width of [1280, 360]) {
    window.setContentSize(width, 900);
    assert.equal(await run("document.documentElement.scrollWidth<=innerWidth"), true);
  }
  await fs.writeFile(path.join(output, "listening-room.png"), (await window.webContents.capturePage()).toPNG());
  const missing = await run(`(async()=>{
    const player=document.querySelector('audio');player.onerror=null;player.src='missing-fixture.wav';
    await new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('No media error')),3000);
      player.addEventListener('error',()=>{clearTimeout(timer);resolve();},{once:true});player.load();});
    const message=document.getElementById('playback-error');
    return !message.hidden&&message.textContent.includes('Cannot play');
  })()`);
  assert.equal(missing, true);
  report.checks.push("360px/1280px layout fits; missing media gives visible error without another voice fallback.");
  window.destroy();
  await fs.writeFile(path.join(output,"voice-report.json"),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));app.quit();
}).catch(async error => {
  report.error=error.stack;
  await fs.mkdir(output,{recursive:true});
  await fs.writeFile(path.join(output,"voice-report.json"),JSON.stringify(report,null,2));
  for(const window of BrowserWindow.getAllWindows())window.destroy();
  console.error(error.stack);app.exit(1);
});
