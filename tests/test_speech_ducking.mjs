import assert from "node:assert/strict";
import test from "node:test";
import {attachSpeechDucking} from "../verona/web/speech-ducking.mjs";
import {startAgent} from "../verona/web/agent-player.mjs";

class Audio extends EventTarget {
  readyState = 1;
  duration = 2;
  paused = true;
  plays = 0;
  async play() {
    this.paused = false;
    this.plays++;
    this.dispatchEvent(new Event("play"));
  }
  pause() {
    if (this.paused) return;
    this.paused = true;
    queueMicrotask(() => this.dispatchEvent(new Event("pause")));
  }
}

const tick = () => new Promise(resolve => setImmediate(resolve));
function fixture(ducker = async () => {}) {
  const calls = [], errors = [], audios = [new Audio(), new Audio()];
  const desktop = {
    results: [],
    onAgent(callback) { this.receive = callback; },
    async agentReady() {},
    async agentResult(value) { this.results.push(value); },
    async speechDucking(value) { calls.push(value); await ducker(value); },
  };
  const playback = attachSpeechDucking(desktop, audios, error => errors.push(error.message));
  return {calls, errors, audios, desktop, playback};
}

test("native confirmation gates speech and restores on stop", async () => {
  let release;
  const ready = new Promise(resolve => { release = resolve; });
  const f = fixture(active => active ? ready : undefined), [audio] = f.audios;
  const playing = f.playback.play(audio);
  await tick();
  assert.equal(audio.plays, 0);
  release();
  await playing;
  await f.playback.stop(audio);
  assert.deepEqual(f.calls, [true, false]);
  assert.equal(audio.plays, 1);
});

test("cancel while awaiting native confirmation never plays and releases the late lease", async () => {
  let release;
  const ready = new Promise(resolve => { release = resolve; });
  const f = fixture(active => active ? ready : undefined), [audio] = f.audios;
  const controller = new AbortController();
  const playing = f.playback.play(audio, controller.signal);
  const rejected = assert.rejects(playing, /cancelled/);
  await tick();
  controller.abort();
  release();
  await rejected;
  await f.playback.stop(audio);
  assert.equal(audio.plays, 0);
  assert.deepEqual(f.calls, [true, false]);
});

test("failed device playback releases the guardian; no successful fallback", async () => {
  const f = fixture(), [audio] = f.audios;
  audio.play = async () => { throw new Error("device unavailable"); };
  await assert.rejects(f.playback.play(audio), /device unavailable/);
  assert.deepEqual(f.calls, [true, false]);
});

test("preview native-control play is intercepted and reacquired; ending restores", async () => {
  const f = fixture(), audio = f.audios[1];
  await audio.play();
  await tick();
  assert.equal(audio.plays, 2);
  assert.equal(audio.paused, false);
  audio.dispatchEvent(new Event("ended"));
  await tick();
  assert.deepEqual(f.calls, [true, false]);
  assert.deepEqual(f.errors, []);
});

test("one audio stopping cannot release another playback's claim", async () => {
  const f = fixture(), [first, second] = f.audios;
  await f.playback.play(first);
  await f.playback.play(second);
  await f.playback.stop(first);
  assert.equal(f.calls.at(-1), true);
  await f.playback.stop(second);
  assert.equal(f.calls.at(-1), false);
});

test("agent completes only after ended and confirmed Spotify restoration", async () => {
  const f = fixture(), [audio] = f.audios;
  await startAgent(f.desktop, async () => ({audio, cache: {}}), () => {},
    error => f.errors.push(error.message), f.playback);
  const task = f.desktop.receive({action: "say", id: "b".repeat(32)});
  await tick();
  assert.deepEqual(f.desktop.results.map(row => row.state), ["playing"]);
  audio.dispatchEvent(new Event("ended"));
  await task;
  assert.deepEqual(f.desktop.results.map(row => row.state), ["playing", "completed"]);
  assert.equal(f.calls.at(-1), false);
});

test("restoration failure makes an agent job explicitly failed", async () => {
  const f = fixture(active => { if (!active) throw new Error("restore unavailable"); });
  const [audio] = f.audios;
  await startAgent(f.desktop, async () => ({audio, cache: {}}), () => {},
    error => f.errors.push(error.message), f.playback);
  const task = f.desktop.receive({action: "say", id: "c".repeat(32)});
  await tick();
  audio.dispatchEvent(new Event("ended"));
  await task;
  assert.equal(f.desktop.results.at(-1).state, "failed");
  assert.match(f.desktop.results.at(-1).error, /restore unavailable/);
});
