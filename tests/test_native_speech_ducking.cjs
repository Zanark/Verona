const assert = require("node:assert/strict");
const {EventEmitter} = require("node:events");
const path = require("node:path");
const {PassThrough, Writable} = require("node:stream");
const test = require("node:test");
const {createSpeechDucking} = require("../desktop/speech-ducking.cjs");

function fixture({ready = true, exitCode = 0, release = true} = {}) {
  const children = [], errors = [];
  const controller = createSpeechDucking({
    python: path.resolve("fixture-python"),
    notify: error => errors.push(error.message),
    launch(executable, args, options) {
      const child = new EventEmitter();
      child.stdout = new PassThrough();
      child.stderr = new PassThrough();
      child.stdin = new Writable({write(_chunk, _encoding, done) { done(); }});
      child.stdin.on("finish", () => setImmediate(() => {
        if (release) child.stdout.write('{"released":true,"pending":0}\n');
        child.emit("close", exitCode, null);
      }));
      children.push({child, executable, args, options});
      if (ready) setImmediate(() => child.stdout.write('{"ready":true}\n'));
      return child;
    },
  });
  return {controller, children, errors};
}

test("native speech waits for readiness, reuses only its own guardian and confirms release", async () => {
  const f = fixture({ready: false});
  let started = false;
  const start = f.controller.setActive(true).then(() => { started = true; });
  await new Promise(setImmediate);
  assert.equal(started, false);
  f.children[0].child.stdout.write('{"ready":true}\n');
  await start;
  await f.controller.setActive(true);
  assert.equal(f.children.length, 1);
  await f.controller.setActive(false);
  assert.deepEqual(f.errors, []);
});

test("guardian failure before readiness rejects speech without launching another helper", async () => {
  const f = fixture({ready: false});
  const start = f.controller.setActive(true);
  const rejected = assert.rejects(start, /exit 1/);
  await new Promise(setImmediate);
  f.children[0].child.emit("close", 1, null);
  await rejected;
  assert.equal(f.children.length, 1);
  assert.equal(f.errors.length, 1);
});

test("an unconfirmed restoration cannot look successful", async () => {
  const f = fixture({release: false});
  await f.controller.setActive(true);
  await assert.rejects(f.controller.setActive(false), /Spotify ducking stopped/);
});

test("native shutdown closes its own control pipe, never another app/process", async () => {
  const f = fixture();
  await f.controller.setActive(true);
  const finished = new Promise(resolve => f.children[0].child.once("close", resolve));
  f.controller.close();
  await finished;
  await assert.rejects(f.controller.setActive(true), /closing/);
  assert.equal(f.children.length, 1);
});

test("the native boundary rejects arbitrary commands", async () => {
  const f = fixture();
  await assert.rejects(f.controller.setActive({process: "other.exe", volume: 1}), /Invalid/);
  assert.equal(f.children.length, 0);
});

test("a released guardian cannot approve new speech before its exit is inspected", async () => {
  const f = fixture({release: false});
  await f.controller.setActive(true);
  f.children[0].child.stdout.write('{"released":true,"pending":0}\n');
  await assert.rejects(f.controller.setActive(true), /ending; inspect/);
  assert.equal(f.children.length, 1);
  await f.controller.setActive(false);
});
