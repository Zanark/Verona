const bridge = window.veronaMenu;
const $ = id => document.getElementById(id);
let state, busy = false;
function failure(error) {
  $("error").textContent = error.message.replace(/^Error invoking remote method 'verona:menu-[a-z-]+': (?:Error: )?/, "");
  $("error").hidden = false;
}
function draw(value) {
  state = value;
  const parts = value.title.split(" | ");
  const structured = parts.length >= 3 && parts[0] === "Verona";
  $("head-name").textContent = structured ? parts.slice(1, -1).join(" | ") : value.title;
  $("model-name").textContent = structured ? parts.at(-1) : "";
  $("model-name").hidden = !structured;
  $("identity").title = value.title;
  $("identity").setAttribute("aria-label", value.title);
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
  $("status").hidden = id !== "manager";
  $("status").textContent = id === "manager" ? "Opening Manager in your browser..." : "";
  try {
    const result = await bridge.action(id, value);
    if (result) state = result;
    if (id === "manager") $("status").textContent = "Manager sent to your browser.";
  }
  catch (error) { $("status").hidden = true; failure(error); }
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
