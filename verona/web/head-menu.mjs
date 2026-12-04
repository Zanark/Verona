const bridge = window.veronaMenu;
const $ = id => document.getElementById(id);
const headVariants = new Map([
  ["claire", "Aster / original Claire"],
  ["mpfb", "Rowan / native MPFB"],
  ["mark", "Kestrel / original Mark"],
  ["reference-structure", "Vale / structural Claire"],
  ["reference-shell", "Linden / subtle Claire"],
  ["male-sharp", "Onyx / sharp-jaw Claire"],
  ["akari", "Akari / anime Claire"],
]);
let state, busy = false;
let drag;
let lastDiagnostic = "";
function opacityPreview() {
  const slider = $("opacity");
  slider.style.setProperty("--range-fill", `${(Number(slider.value) - Number(slider.min)) /
    (Number(slider.max) - Number(slider.min)) * 100}%`);
  $("opacity-value").textContent = `${Math.round(Number(slider.value))}%`;
}
function failure(error) {
  $("error").textContent = error.message.replace(/^Error invoking remote method 'verona:menu-[a-z-]+': (?:Error: )?/, "");
  $("error").hidden = false;
}
function draw(value) {
  state = value;
  if (value.diagnostic && value.diagnostic !== lastDiagnostic) {
    lastDiagnostic = value.diagnostic;
    failure(Error(`Last head issue: ${value.diagnostic}`));
  }
  const parts = value.title.split(" | ");
  const structured = parts.length >= 3 && parts[0] === "Verona";
  const model = structured ? parts.at(-1) : "";
  const variant = headVariants.get(model.toLowerCase()) ?? model;
  $("head-name").textContent = structured ? parts.slice(1, -1).join(" | ") : value.title;
  $("model-name").textContent = variant;
  $("model-name").hidden = !structured;
  const identity = structured ? [...parts.slice(0, -1), variant].join(" | ") : value.title;
  $("identity").title = identity;
  $("identity").setAttribute("aria-label", identity);
  const controls = new Map(value.controls.map(control => [control.id, control]));
  const zoom = controls.get("zoom"), opacity = controls.get("head-opacity"), pin = controls.get("pin-overlay");
  $("zoom-value").textContent = zoom ? `${Math.round(zoom.value * 100)}%` : "-";
  $("smaller").disabled = busy || !zoom || zoom.disabled || zoom.value <= zoom.min;
  $("larger").disabled = busy || !zoom || zoom.disabled || zoom.value >= zoom.max;
  $("fit").disabled = busy || !zoom || zoom.disabled;
  $("opacity").disabled = busy || !opacity || opacity.disabled;
  if (opacity) {
    for (const key of ["min", "max", "step", "value"]) $("opacity")[key] = opacity[key];
    opacityPreview();
  }
  $("pin").disabled = busy || !pin || pin.disabled;
  $("pin").setAttribute("aria-pressed", String(pin?.value === true));
  for (const id of ["manager", "close"]) $(id).disabled = busy;
}
async function action(id, value) {
  const restoreOpacityFocus = document.activeElement === $("opacity");
  busy = true; $("error").hidden = true; draw(state);
  $("status").hidden = id !== "manager";
  $("status").textContent = id === "manager" ? "Opening Manager in your browser..." : "";
  try {
    const result = await bridge.action(id, value);
    if (result) state = result;
    if (id === "manager") $("status").textContent = "Manager sent to your browser.";
  }
  catch (error) { $("status").hidden = true; failure(error); }
  finally {
    busy = false; draw(state);
    if (restoreOpacityFocus && document.activeElement === document.body && !$("opacity").disabled) {
      $("opacity").focus();
    }
  }
}
function zoomBy(delta) {
  const zoom = state.controls.find(control => control.id === "zoom");
  return action("zoom", Math.round(Math.max(zoom.min, Math.min(zoom.max, zoom.value + delta)) * 100) / 100);
}
$("smaller").onclick = () => zoomBy(-.1);
$("larger").onclick = () => zoomBy(.1);
$("fit").onclick = () => action("zoom", 1);
$("opacity").addEventListener("input", opacityPreview);
$("opacity").addEventListener("change", () => action("head-opacity", Number($("opacity").value)));
$("pin").onclick = () => action("pin-overlay", $("pin").getAttribute("aria-pressed") !== "true");
for (const id of ["manager", "close"]) $(id).onclick = () => action(id);
$("dismiss").onclick = () => bridge.dismiss().catch(failure);
async function moveDrag(current) {
  if (current.running) return;
  current.running = true;
  try {
    await current.ready;
    while (current.point) {
      const {x, y} = current.point;
      current.point = null;
      await bridge.drag("move", x, y);
    }
    if (current.ended) { await bridge.drag("end"); if (drag === current) drag = null; }
  } catch (error) {
    if (drag === current) drag = null;
    if ($("menu-drag").hasPointerCapture(current.id)) $("menu-drag").releasePointerCapture(current.id);
    failure(error);
    await bridge.drag("end").catch(failure);
  } finally { current.running = false; }
}
$("menu-drag").addEventListener("pointerdown", event => {
  if (event.button !== 0 || !event.isPrimary || drag) return;
  try { $("menu-drag").setPointerCapture(event.pointerId); }
  catch (error) { failure(error); return; }
  drag = {id: event.pointerId, point: null, ended: false, running: false,
    ready: bridge.drag("begin", event.screenX, event.screenY)};
  moveDrag(drag);
});
$("menu-drag").addEventListener("pointermove", event => {
  if (!drag || drag.ended || event.pointerId !== drag.id) return;
  drag.point = {x: event.screenX, y: event.screenY};
  moveDrag(drag);
});
for (const name of ["pointerup", "pointercancel", "lostpointercapture"]) {
  $("menu-drag").addEventListener(name, event => {
    if (!drag || drag.ended || event.pointerId !== drag.id) return;
    drag.ended = true;
    if ($("menu-drag").hasPointerCapture(event.pointerId)) $("menu-drag").releasePointerCapture(event.pointerId);
    moveDrag(drag);
  });
}
document.addEventListener("keydown", event => { if (event.key === "Escape") bridge.dismiss().catch(failure); });
bridge.onState(draw);
try { draw(await bridge.read()); $("manager").focus(); }
catch (error) { failure(error); }
