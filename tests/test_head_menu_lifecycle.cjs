const assert = require("node:assert/strict");
const {EventEmitter} = require("node:events");
const test = require("node:test");
const {installHeadMenu} = require("../desktop/head-menu.cjs");

function fixture() {
  const handlers = new Map(), head = new EventEmitter(), popups = [];
  Object.assign(head, {
    getBounds: () => ({x: 0, y: 0, width: 480, height: 600}),
    getContentBounds: () => ({x: 0, y: 0, width: 480, height: 600}),
    isDestroyed: () => false,
    webContents: {send() {}},
  });
  const menu = installHeadMenu({
    BrowserWindow: class extends EventEmitter {
      constructor() {
        super();
        popups.push(this);
        this.webContents = Object.assign(new EventEmitter(), {setWindowOpenHandler() {}});
      }
      removeMenu() {}
      isDestroyed() { return this.destroyed === true; }
      destroy() { this.destroyed = true; this.reject?.(Error("ERR_FAILED (-2) loading head-menu.html")); }
      loadURL() { return new Promise((resolve, reject) => { this.resolve = resolve; this.reject = reject; }); }
    },
    ipcMain: {handle: (name, callback) => handlers.set(name, callback)},
    screen: {getDisplayMatching: () => ({workArea: {x: 0, y: 0, width: 1920, height: 1080}})},
    window: head, isolated: {}, origin: "http://127.0.0.1:1234", trusted() {},
  });
  return {menu, popups, open: () => handlers.get("verona:menu-open")({}, {title: "Fixture", controls: []},
    {x: 0, y: 0, width: 50, height: 28})};
}

test("dismissing a still-loading popup is cancellation, not a head failure", async () => {
  const f = fixture();
  const opening = f.open();
  f.menu.dismiss();
  await opening;
  assert.equal(f.popups.length, 1);
  assert.equal(f.popups[0].isDestroyed(), true);
});

test("a second toggle while loading cancels only the owned popup", async () => {
  const f = fixture();
  const opening = f.open();
  await f.open();
  await opening;
  assert.equal(f.popups.length, 1);
});

test("a genuine navigation failure still rejects explicitly", async () => {
  const f = fixture();
  const opening = f.open();
  f.popups[0].reject(Error("Fixture network unavailable"));
  await assert.rejects(opening, /Head controls could not open: Fixture network unavailable/);
});
