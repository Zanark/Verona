export const BROW_FIELDS = [
  {id: "thickness", label: "Thickness", min: .08, max: 1, step: .02, value: .34, unit: " cm"},
  {id: "length", label: "Length", min: 1.5, max: 4.5, step: .05, value: 3.2, unit: " cm"},
  {id: "arch", label: "Arch", min: -.3, max: 1.1, step: .05, value: .45, unit: " cm"},
  {id: "angle", label: "Outer-end angle", min: -25, max: 25, step: 1, value: 0, unit: " deg"},
  {id: "height", label: "Height offset", min: -.5, max: 1.2, step: .05, value: 0, unit: " cm"},
  {id: "spacing", label: "Inner spacing offset", min: -.6, max: .9, step: .05, value: 0, unit: " cm"},
  {id: "taper", label: "Tail taper", min: 0, max: 100, step: 1, value: 75, unit: "%"},
  {id: "peak", label: "Arch position", min: 20, max: 80, step: 1, value: 60, unit: "%"},
  {id: "angularity", label: "Angularity", min: 0, max: 100, step: 1, value: 0, unit: "%"},
];

export const BROW_PRESETS = [
  {id: "original", label: "Original (unchanged)"},
  {id: "natural", label: "Natural sweep", values: [.34, 3.2, .45, 0, 0, 0, 75, 60, 0]},
  {id: "bold", label: "Bold straight", values: [.88, 3.45, .05, 0, .05, -.15, 20, 50, 0]},
  {id: "fine-arch", label: "Fine high arch", values: [.16, 3.4, .95, -4, .05, .1, 90, 65, 0]},
  {id: "angular", label: "Angular lift", values: [.54, 2.85, .75, 12, 0, .15, 65, 70, 100]},
  {id: "downturned", label: "Soft downturned", values: [.46, 3.05, .25, -13, .25, 0, 60, 30, 0]},
  {id: "custom", label: "Custom"},
];

export function attachEyebrows(container, draw) {
  const preset = document.createElement("select");
  preset.id = "brow-preset";
  preset.setAttribute("aria-label", "Eyebrow preset");
  for (const style of BROW_PRESETS) preset.add(new Option(style.label, style.id));
  const label = document.createElement("label");
  label.htmlFor = preset.id;
  label.append("Preset", preset);
  const grid = document.createElement("div");
  grid.className = "settings-grid";
  container.append(label, grid);
  const controls = BROW_FIELDS.map(field => {
    const label = document.createElement("label"), output = document.createElement("output");
    const input = document.createElement("input");
    input.id = `brow-${field.id}`;
    input.type = "range";
    for (const key of ["min", "max", "step", "value"]) input[key] = String(field[key]);
    input.setAttribute("aria-label", `Eyebrow ${field.label.toLowerCase()}`);
    label.htmlFor = input.id;
    output.htmlFor = input.id;
    label.append(field.label, output, input);
    grid.append(label);
    input.addEventListener("input", () => { preset.value = "custom"; refresh(); draw(); });
    return {input, output, field};
  });
  const values = new Float32Array(9);
  function refresh() {
    controls.forEach(({input, output, field}, i) => {
      values[i] = Number(input.value);
      output.value = `${input.value}${field.unit}`;
    });
    values[3] *= Math.PI / 180;
    for (const i of [6, 7, 8]) values[i] /= 100;
  }
  preset.addEventListener("input", () => {
    const style = BROW_PRESETS.find(style => style.id === preset.value);
    if (!style) throw Error("Choose an available eyebrow preset.");
    controls.forEach(({input, field}, i) => {
      if (style.values || style.id === "original") input.value = String(style.values?.[i] ?? field.value);
    });
    refresh();
    draw();
  });
  refresh();
  return {values, custom: () => preset.value !== "original"};
}

export const EYEBROW_GLSL = `
  uniform bool customBrowShape;
  uniform float browShape[9];
  float shapedEyebrow(vec3 p) {
    float t=(abs(p.x-.08)-1.5-browShape[5])/browShape[1];
    if(t<0.0 || t>1.0) return 0.0;
    float peak=browShape[7];
    float triangle=t<peak ? t/peak : (1.0-t)/(1.0-peak);
    float curve=mix(sin(clamp(triangle,0.0,1.0)*1.5707963),triangle,browShape[8]);
    float y=149.2+browShape[4]+browShape[2]*curve
      +tan(browShape[3])*browShape[1]*(t-.5);
    float halfWidth=.5*browShape[0]*mix(1.0,.08,browShape[6]*t);
    float aa=max(fwidth(p.y)*.65,.018);
    return (1.0-smoothstep(halfWidth,halfWidth+aa,abs(p.y-y)))
      *smoothstep(0.0,.04,t)*(1.0-smoothstep(.96,1.0,t))*smoothstep(1.6,2.5,p.z);
  }
`;
