# Custom glass controls without native acrylic (vr-106)

Research date: December 3, 2026. Scope: the temporary head-controls popup,
not the manager workspace, face renderer or desktop observation.

## Superseding appearance feedback (vr-108)

The owner then rejected the wide Manager action's glowing/coloured border.
The shared oversized `button::before` lens is visually disproportionate on a
wide action and also activates on its initial renderer focus. Suppress only
Manager's decorative frame; retain the shared glass face, native action,
hover feedback and keyboard outline. Other small-button lenses stay unchanged.
`manager-rim-108-before` rejects the old CSS; actual isolated
`manager-rim-108-01` passes and its hover/focus captures were inspected.
This scoped correction supersedes the earlier large Manager lens shown in
historical captures, not the entire material system or focus accessibility.

The latest collapsed-entry correction is about hierarchy, not stronger effects:
vertical grip dots plus horizontal menu dots looked like two competing buttons.
Use one50x28shell with a subdued native drag ridge and a distinct sliders
action. Glass belongs to the shared shell, not separate button wells.
`session-controls.mjs` preserves a real native button on both layouts and keeps
the non-native `details`/direct-child `summary` fallback intact.
Actual inspected crops and `compact-tab-108-01` confirm both paths;
`compact-menu-108-01` retains the expanded380x243panel and native slider.
See chapter10 and `docs/media/head-tab-vr108.png`. This is the owner's explicit
request to remove competing dot affordances, not approval of the replacement's
appearance or a universal ban on ellipsis controls.

The first authored treatment was still too grey for the owner. More opaque
control plates everywhere would defeat the requested translucency; current
CSS instead reduces broad tint and confines stronger backing to small text/
readout regions. A pointer-inert pseudo-element supplies the raised hover/
keyboard-focus lens without changing layout or native window size.

Subsequent explicit choices remove duplicate Verona header branding, reduce
the head name to14pxand use cohesive Material-inspired duotone vectors.
Always on top uses overlapping rounded windows, blue while active and muted
otherwise. The red trash action closes the head for everyone; the owner explicitly keeps the separate dismiss-only X.
The dotted header grip moves the head and panel together through narrow,
owned-window IPC. The native range input gains an authored translucent thumb/
filled track without replacing keyboard/range behavior. All glyphs are original inline SVG, not an external
font/CDN or a copy of supplied art. The liked half-circle opacity metaphor stays.

Actual final receipt: `.local/qualification/glass108-13/menu-report.json`.
The normal popup measures380x243; selected panel alpha is0.1490, compared
with the owner's rejected grey-heavy treatment. Sampled name/zoom/model text
ratios over white are5.83/5.79/13.01. Hover/focus does not enlarge the native
window. The owner then clarified that they liked the original rounded glass
thumb, not the clear-centre redesign. Restore its gradients, rim/shadows and
small in-document blur. Their latest reference reverses the extra15%opacity
reduction: preserve the original translucency and a perfect circle.
Actual sampled thumb/backing alpha is0.7451/0.3294. CDP inspection of the
native thumb confirms28x28rendered dimensions and50%border radius.
These are bounded technical observations, not universal transparency/
contrast guarantees, OS-focus qualification or owner acceptance.

The remaining sections explain the original material decision. Their earlier
larger product/instance/model hierarchy is historical, not the current layout.

## What the references can actually become

The owner rejects the previous acrylic-dependent appearance and its visible
material label. They explicitly like the half-circle transparency icon, but
reject misaligned zoom glyphs, ambiguous reset, undiscoverable manager access
and tiny identity text. Supplied images guide material cues, not copied assets
or a promise of the platform-specific Apple Liquid Glass implementation.

[Electron's transparent-window documentation](https://www.electronjs.org/docs/latest/tutorial/custom-window-styles#transparent-windows)
explicitly states that CSS blur applies only to the window's web contents,
not other applications below it. A transparent BrowserWindow provides alpha
composition; it does not give CSS a desktop image.
[MDN's backdrop-filter explanation](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/backdrop-filter)
defines the sampled region up to the nearest backdrop root. An ancestor filter,
opacity or mask can further restrict that sample. Increasing blur cannot
recover pixels that Chromium does not own.

Three alternatives therefore have materially different contracts:

| Technique | What it provides | Decision |
|---|---|---|
| Native acrylic | OS-composed material, affected by platform/policy | Rejected by the owner for this menu |
| Captured desktop plus SVG displacement | A sampled image, with capture permissions, staleness and privacy costs | Out of scope; never introduced for decoration |
| Authored CSS optical layers over native alpha | Transparent tint, static reflections, sculpted edges and shadows; in-document blur where content exists | Selected |

[SVG feDisplacementMap](https://developer.mozilla.org/en-US/docs/Web/SVG/Reference/Element/feDisplacementMap)
displaces an input image using another image's channel values. It could
refract an owned image, not absent desktop pixels.
Adding a WebGL scene or animated noise would increase ownership and idle work
without solving that boundary. Static radial/linear gradients, inset keylines,
local control wells and a consistent upper-left light give the small palette
depth without a shader, captured wallpaper, remote assets or animation loop.
Keep the actual hit target and glyph above decorative optics.

## Interaction before decoration

`desktop/head-menu.cjs:installHeadMenu` already routes the grid button through
prepared Python to `verona.agent.main`'s `open-manager`: authenticated readiness
first, then the default browser. It never creates or recovers a manager.
The owner could not find/use it; existence in source did not establish
discoverability. A written **Verona Manager** action is appropriate here even
in an icon-led palette. The original reported launch failure remains unknown;
new success and failure fixtures must test the actual operation boundary.

Plus/minus use matching SVG viewboxes and centered paths, not different font
baselines. Reset uses a return arrow and visible100% target, not expand-arrows
that suggest fullscreen. Product, instance and model remain distinct identities;
essential names wrap rather than becoming an unreadable pipe-separated string.

## Legibility, cost and qualification boundary

[WCAG non-text contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)
requires meaningful control/state cues to remain distinguishable, generally
3:1 with its exceptions. Decorative glass borders are not substitutes for
contrasting glyphs/focus. Text needs its own
[contrast check](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html).
Arbitrary desktop backgrounds make universal translucent-text contrast claims
unsafe: local control backing and reduced-transparency/forced-color surfaces
preserve a predictable recovery path.

Qualification must inspect actual encoded popup captures over synthetic owned
content, vector alignment, minimum sizes, long names, narrow bounds, keyboard
operation, native parent resize, manager opening/error and teardown. No capture
of another app, new neural probe, listening acceptance or owner approval follows
from these UI checks. Runtime/source adoption remains separate from publication.
