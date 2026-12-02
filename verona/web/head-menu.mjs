const bridge = window.veronaMenu;
const $ = id => document.getElementById(id);
let state, busy = false;
function failure(error) { $("error").textContent = error.message; $("error").hidden = false; }
function draw(value) {
  state = value;
  $("identity").textContent = value.title;
  $("identity").title = value.title;
  if (typeof value.acrylic === "boolean") {
    document.body.classList.toggle("solid", !value.acrylic);
    $("material").textContent = value.acrylic ? "Acrylic requested" : "Solid fallback";
    $("material").title = "Windows may reduce effects for accessibility, power or inactive windows.";
  }
  const controls = new Map(value.controls.map(control => [control.id, control]));
  const zoom = controls.get("zoom"), opacity = controls.get("head-opacity"), pin = controls.get("pin-overlay");
  $("zoom-value").textContent = zoom ? `${Math.round(zoom.value * 100)}%` : "-";
  $("smaller").disabled = busy || !zoom || zoom.disabled || zoom.value <= zoom.min;
  $("larger").disabled = busy || !zoom || zoom.disabled || zoom.value >= zoom.max;
  $("fit").disabled = busy || !zoom || zoom.disabled;
  $("opacity").disabled = busy || !opacity || opacity.disabled;
  if (opacity) {
    for (const key of ["min", "max", "step", "value"]) $("opacity")[key] = opacity[key];
    $("opacity-value").textContent = `${Math.round(opacity.value)}%`;
  }
  $("pin").disabled = busy || !pin || pin.disabled;
  $("pin").setAttribute("aria-pressed", String(pin?.value === true));
  for (const id of ["manager", "close"]) $(id).disabled = busy;
}
async function action(id, value) {
  busy = true; $("error").hidden = true; draw(state);
  try { const result = await bridge.action(id, value); if (result) state = result; }
  catch (error) { failure(error); }
  finally { busy = false; draw(state); }
}
function zoomBy(delta) {
  const zoom = state.controls.find(control => control.id === "zoom");
  return action("zoom", Math.round(Math.max(zoom.min, Math.min(zoom.max, zoom.value + delta)) * 100) / 100);
}
$("smaller").onclick = () => zoomBy(-.1);
$("larger").onclick = () => zoomBy(.1);
$("fit").onclick = () => action("zoom", 1);
$("opacity").addEventListener("input", () => { $("opacity-value").textContent = `${$("opacity").value}%`; });
$("opacity").addEventListener("change", () => action("head-opacity", Number($("opacity").value)));
$("pin").onclick = () => action("pin-overlay", $("pin").getAttribute("aria-pressed") !== "true");
for (const id of ["manager", "close"]) $(id).onclick = () => action(id);
$("dismiss").onclick = () => bridge.dismiss().catch(failure);
document.addEventListener("keydown", event => { if (event.key === "Escape") bridge.dismiss().catch(failure); });
bridge.onState(draw);
try { draw(await bridge.read()); $("manager").focus(); }
catch (error) { failure(error); }
