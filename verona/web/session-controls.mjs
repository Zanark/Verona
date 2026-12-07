export function attachSessionControls(desktop, failure) {
  const nativeMenu = Boolean(desktop.headMenu && desktop.onMenuAction);
  let options = document.getElementById("overlay-options");
  if (!options) {
    const menu = document.createElement(nativeMenu ? "div" : "details");
    menu.className = "session-menu";
    const toggle = document.createElement(nativeMenu ? "button" : "summary");
    if (nativeMenu) { toggle.id = "overlay-toggle"; toggle.type = "button"; }
    toggle.textContent = "...";
    toggle.setAttribute("aria-label", "Floating controls");
    options = document.createElement("div");
    options.className = "session-options";
    menu.append(toggle, options);
    document.body.append(menu);
    const drag = document.createElement("span");
    drag.className = "drag-handle";
    drag.textContent = "Drag to move";
    const close = document.createElement("button");
    close.type = "button";
    close.textContent = "Close head";
    close.addEventListener("click", async () => {
      try { await desktop.command("close"); }
      catch (error) { failure(error); }
    });
    options.append(drag, close);
    if (!nativeMenu) {
      document.addEventListener("keydown", event => {
        if (event.key === "Escape" && menu.open) { menu.open = false; toggle.focus(); }
      });
      document.addEventListener("pointerdown", event => {
        if (!menu.contains(event.target)) menu.open = false;
      });
    }
  }
  let pin = document.getElementById("pin-overlay");
  if (!pin) {
    pin = document.createElement("input");
    pin.id = "pin-overlay";
    pin.type = "checkbox";
    pin.checked = true;
    pin.addEventListener("input", async () => {
      try { await desktop.command("pin", pin.checked); }
      catch (error) { failure(error); }
    });
  }
  pin.setAttribute("aria-label", "Always on top");
  const pinLabel = document.createElement("label");
  pinLabel.className = "session-pin";
  pinLabel.append(pin, document.createTextNode("Always on top"));
  options.append(pinLabel);
  document.getElementById("follow-eyes")?.setAttribute("aria-label", "Follow cursor (eyes or head)");
  const excluded = new Set(["text", "seek", "preview", "generate", "idle-action",
    "quick-opacity"]);
  const elements = () => [...document.querySelectorAll("input,select")].filter(element =>
    element.id && !excluded.has(element.id) && !/(?:-color|-hex)$/.test(element.id)
    && ["checkbox", "range", "number", "select-one"].includes(element.type));
  const describe = () => elements().map(element => ({
    id: element.id, type: element.type,
    label: element.getAttribute("aria-label") || element.id.replaceAll("-", " "),
    value: element.type === "checkbox" ? element.checked : element.value,
    // Collapsing the menu must not disable pinning from the central manager.
    disabled: element.disabled || (element !== pin && Boolean(element.closest("[hidden]"))),
    min: element.min || "", max: element.max || "", step: element.step || "",
    options: element.tagName === "SELECT" ? [...element.options].map(option =>
      ({value: option.value, label: option.textContent, disabled: option.disabled})) : [],
  }));
  let timer;
  const report = revision => desktop.agentControls({controls: describe(), revision}).catch(failure);
  const changed = () => { clearTimeout(timer); timer = setTimeout(() => report(null), 40); };
  for (const element of elements()) element.addEventListener("input", changed);
  const observer = new MutationObserver(changed);
  observer.observe(document.body, {subtree: true, attributes: true,
    attributeFilter: ["disabled", "hidden"]});
  const apply = async settings => {
    const available = new Map(elements().map(element => [element.id, element]));
    const updates = Object.entries(settings).map(([id, value]) => {
      const element = available.get(id);
      if (!element || element.disabled) throw new Error(`Control ${id} is not available in this head.`);
      const probe = element.cloneNode(true);
      if (element.type === "checkbox") {
        if (typeof value !== "boolean") throw new Error(`${id} requires true or false.`);
        probe.checked = value;
      } else {
        if (typeof value !== "string" || value.length > 200) throw new Error(`Invalid ${id} value.`);
        if (element.tagName === "SELECT" &&
            ![...element.options].some(option => option.value === value && !option.disabled)) {
          throw new Error(`Choose an available ${id} option.`);
        }
        if (element.tagName !== "SELECT" && (!Number.isFinite(Number(value)) ||
            (element.min !== "" && Number(value) < Number(element.min)) ||
            (element.max !== "" && Number(value) > Number(element.max)))) {
          throw new Error(`${id} is outside its supported range.`);
        }
        probe.value = value;
        if (!probe.checkValidity()) throw new Error(`Invalid ${id} value.`);
      }
      return [element, value];
    });
    for (const [element, value] of updates) {
      if (element.id === "voice") {
        await window.veronaVoice.select(value);
        continue;
      }
      if (element.type === "checkbox") element.checked = value;
      else element.value = value;
      element.dispatchEvent(new Event("input", {bubbles: true}));
    }
    return describe();
  };
  document.documentElement.classList.add("managed-head");
  const label = document.createElement("div");
  label.className = "session-label";
  label.textContent = document.title;
  options.append(label);
  if (nativeMenu) {
    const toggle = document.getElementById("overlay-toggle") || document.querySelector(".session-menu summary");
    toggle.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h4m4 0h8M4 16h10m4 0h2"/><circle cx="10" cy="8" r="2"/><circle cx="16" cy="16" r="2"/></svg>';
    toggle.title = "Head controls";
    toggle.setAttribute("aria-label", "Expand floating controls");
    toggle.setAttribute("aria-expanded", "false");
    toggle.setAttribute("aria-haspopup", "dialog");
    let diagnostic = "";
    const snapshot = () => ({title: document.title, ...(diagnostic ? {diagnostic} : {}), controls: elements()
      .filter(element => ["zoom", "head-opacity", "pin-overlay"].includes(element.id))
      .map(element => ({id: element.id, disabled: element.disabled,
        value: element.type === "checkbox" ? element.checked : Number(element.value),
        ...(element.type === "checkbox" ? {} : {min: Number(element.min),
          max: Number(element.max), step: Number(element.step)})}))});
    const errorPanel = document.getElementById("error");
    const captureDiagnostic = () => {
      if (!errorPanel || errorPanel.hidden || !errorPanel.textContent.trim()) return;
      diagnostic = errorPanel.textContent.length > 1000
        ? errorPanel.textContent.slice(0, 997) + "..." : errorPanel.textContent;
      toggle.title = "Head controls - last issue available inside";
      desktop.menuState(snapshot()).catch(error => console.error(error));
    };
    if (errorPanel) {
      new MutationObserver(captureDiagnostic).observe(errorPanel, {
        attributes: true, attributeFilter: ["hidden"], childList: true, subtree: true, characterData: true,
      });
      captureDiagnostic();
    }
    toggle.addEventListener("click", event => {
      event.preventDefault(); event.stopImmediatePropagation();
      const {x, y, width, height} = toggle.getBoundingClientRect();
      desktop.headMenu(snapshot(), {x, y, width, height}).catch(failure);
    }, true);
    const grip = document.createElement("span");
    grip.className = "head-drag-grip drag-handle";
    grip.title = "Drag this dotted area to move the head";
    grip.setAttribute("aria-label", "Drag this dotted area to move the head");
    const tab = document.createElement("div");
    tab.className = "head-control-tab";
    toggle.before(tab);
    tab.append(grip, toggle);
    desktop.onMenuAction(async ({requestId, id, value, error: nativeError, open}) => {
      if (id === "error") { failure(Error(nativeError)); return; }
      if (id === "visibility") {
        toggle.setAttribute("aria-expanded", String(open));
        toggle.setAttribute("aria-label", `${open ? "Collapse" : "Expand"} floating controls`);
        return;
      }
      try {
        if (!["zoom", "head-opacity", "pin-overlay"].includes(id)) throw Error("Unknown head menu control.");
        await apply({[id]: id === "pin-overlay" ? value : String(value)});
        await desktop.menuResult({requestId, state: snapshot()});
      } catch (error) {
        failure(error);
        await desktop.menuResult({requestId, error: error.message}).catch(failure);
      }
    });
    for (const element of elements().filter(element => ["zoom", "head-opacity", "pin-overlay"].includes(element.id))) {
      element.addEventListener("input", () => desktop.menuState(snapshot()).catch(failure));
    }
    desktop.onMode?.(() => desktop.menuState(snapshot()).catch(failure));
  }
  return {apply, report, describe};
}
