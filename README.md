<p align="center">
  <img src="docs/media/showcase-vr127-hero.gif" alt="Current Verona speaks fictional horror dialogue front-facing, with red mechanical irises, explicitly authored expressions and cyan whole-phrase captions" width="900">
</p>

<details>
<summary><strong>Explore Milestone 2: seven faces, living hair and resource-aware desktop</strong></summary>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/branding/verona-lockup-dark.png">
    <img src="docs/branding/verona-lockup-light.png" alt="Verona: local voice, living faces" width="900">
  </picture>
</p>

# Verona

**[v1.2.1 - Milestone 2](https://github.com/Zanark/Verona/releases/tag/v1.2.1)** · **7 December 2026** (Asia/Kolkata). Windows-local source release.
[Release notes](docs/releases/v1.2.1.md) · [Milestone architecture](docs/chapters/12-second-milestone.md) · [First public release](https://github.com/Zanark/Verona/releases/tag/v1.0.0)

[Maintainer: manually create a verified source release](docs/releases/README.md).
Pushing code alone does not publish one.

**Type a sentence. Hear a local voice. Give it a face.**

Windows-local speech, CPU neural motion and an animated WebGL face.
No camera, microphone or cloud runtime.

[Setup & controls](docs/prototype-guide.md) · [Agent skill](.github/skills/verona/SKILL.md) · [Engineering book & journals](book/README.md) · [Media provenance](docs/media/README.md)

```powershell
.\Verona.cmd
```

**Know which chat is speaking:** agent `say`/`shared-say` now require
`--speaker "WorkDesk"` (replace with the sending chat's real readable name).
Verona says "From WorkDesk." before the update in the same queued utterance;
missing names and UUID labels fail instead of being spoken. Chats supply their
names explicitly; this does not automatically discover Agency titles.

One manager, individual or shared heads. Seven selectable models; **Kokoro-only
offline speech**, with 28 English styles labelled female/male by the voice pack.
**New heads default to Random** across those seven variants; choose a specific
variant in the Manager or with `--model` to override. Existing heads keep their
model. Independent random choices can repeat; there is no rotation history.
Different physical heads cannot reserve the same voice; chats sharing one head
share its voice. Microsoft speech is archived, not a fallback. A fresh checkout needs
[setup](docs/prototype-guide.md), not just this command.

**Less empty head-window space:** managed native heads crop around their
geometry and movement without shrinking the face. A compact dotted drag handle
sits beside the unchanged sliders button. New Windows heads default to **Show this window on
all desktops**, separately from Always on top; manual unpin is respected.
[Mechanism and platform limits](docs/chapters/10-desktop-overlay-and-gaze.md#a-smaller-window-not-a-smaller-face-vr-123).

**Find expensive heads:** open **Performance consumption** in the Manager.
CPU, resident RAM, private commit, I/O and process-count graphs are visible
together for each head, the Manager and the combined total. Click any graph
to expand it; stills and detailed process inspection remain available.
Shared-browser rendering and
driver GPU/VRAM are explicitly excluded; working-set sums are not unique
physical RAM. [Measurement and ownership limits](docs/chapters/10-desktop-overlay-and-gaze.md#which-head-is-using-the-machine-vr-122).

**Multiple chats, one warm head:** name the head you want. Otherwise choose in
the manager within two minutes; no answer creates a new head. No heads yet?
One is created immediately, with a generated one-word name from65.6million
pronounceable combinations, without saving a name history. Existing and retired
names are excluded; historical repeats remain probabilistic. Existing heads
such as **Arlo** keep their names.
Shared speech queues instead of overlapping; each chat can cancel only its own.
User-directed chats can now save visual profiles for their FIFO turns; the
last-used appearance stays. Explicitly authorised model/policy replacement
preserves the logical head, memberships and waiting work through a startup
pause. [Profiles and replacement limits](docs/prototype-guide.md#user-directed-live-changes-and-per-chat-profiles-vr-107).

```powershell
.\VeronaAgent.cmd join --client <your-chat-uuid-without-hyphens> --head Arlo
```

Omit `--head Arlo` for timed selection. [Agent workflow and limits](.github/skills/verona/SKILL.md).

**Controls without a second face:** custom glass head controls use translucent
layers and raised hover/focus lenses, not Windows acrylic. Compact head/model
details, duotone vector icons, a clear100%reset and a labelled **Verona Manager**
action keep the menu usable. Overlapping windows toggle Always on top; the
red trash button closes the head for every joined chat.
The wider Manager action keeps the shared glass edge without an oversized
glowing frame; its keyboard focus outline remains visible.
X dismisses only the panel; its dotted grip moves the head and panel together.
The opacity slider has a translucent glass thumb without replacing native input.
[Design and limits](docs/research/custom-glass-controls.md).

<p align="center"><img src="docs/media/showcase-vr127-controls.gif" width="100%" alt="Current compact glass popup changes original-head opacity through native IPC, over an authored checkerboard with visible red Close and Manager actions"></p>

*Current production popup over an authored checkerboard; an owned synthetic
head confirms opacity changes. Capture-only fixture, not a full native
regression pass, desktop image or cross-application blur.*

[Export an offline voice listening room](docs/prototype-guide.md#listen-to-every-installed-voice)
with one fixed sample per installed voice. Operator maintenance blocks normal
startup; retired head names cannot be silently recreated.
[Selected-window observation](docs/research/selected-window-observation.md) is
research only, not enabled desktop capture.

## One workspace, visible costs

<p align="center">
  <img src="docs/media/showcase-vr127-manager.gif" alt="Current Manager sharing, workspace, controls and Appearance panels with clearly labelled fixture data" width="50%"><img src="docs/media/showcase-vr127-resources.gif" alt="Eight resource graphs at a glance, process detail and expanded charts, including the narrow layout; numbers are illustrative fixture values" width="50%">
</p>

*Actual production UI with deterministic synthetic heads and illustrative
metrics, shown as held states. This is not a recording of current machine
consumption. [Understand the measurements](docs/chapters/12-second-milestone.md#measure-the-owner-tree-not-an-attractive-percentage).*

## Shared appearance, four presentations

<p align="center">
  <img src="docs/media/showcase-vr127-appearance.gif" alt="Original, bold, angular and fine-arch eyebrows with additional eye glow and independent visible-eye brightness at reduced head opacity" width="50%"><img src="docs/media/showcase-vr127-views.gif" alt="The current production face moves through Surface, FaceMesh, FaceDot and UniformPolygons with shared hair, colors and density controls" width="50%">
</p>

*Brow presets, additional glow and opacity use the same live controls as
per-chat visual profiles. Four presentations share one motion clip, not four
neural models. Facial conditioning does not add emotional vocal prosody.*

## Meet the heads

**Seven selectable combinations, including Akari.**
Neutral and all ten emotions; four shared views. Opaque mouths by default.

### Aster · Rowan

<p align="center">
  <img src="docs/media/model-vr127-claire.gif" alt="Aster, original Claire, speaking through neutral and ten emotions in Surface, FaceMesh, FaceDot and UniformPolygons" width="50%"><img src="docs/media/model-vr127-mpfb.gif" alt="Rowan, native MPFB driven by Claire, in the same four views with current reduced effective emotion gain" width="50%">
</p>

Claire (`claire`) · Native MPFB with Claire motion (`mpfb`).

### Kestrel · Onyx

<p align="center">
  <img src="docs/media/model-vr127-mark.gif" alt="Kestrel, actual Mark network and topology, speaking with textured curls fade in all four views" width="50%"><img src="docs/media/model-vr127-male-sharp.gif" alt="Onyx, the sharp-jaw Claire sculpt, speaking in all four views" width="50%">
</p>

Mark (`mark`) · Sharp-jaw Claire sculpt (`male-sharp`).

### Vale · Linden

<p align="center">
  <img src="docs/media/model-vr127-reference-structure.gif" alt="Vale, stronger reference-shaped Claire, speaking through every emotion in four presentations" width="50%"><img src="docs/media/model-vr127-reference-shell.gif" alt="Linden, the historical subtle reference-shaped Claire retained for comparison, in four presentations" width="50%">
</p>

Structural Claire (`reference-structure`) · Subtle Claire (`reference-shell`).

### Akari

Teal eyes, attached lashes, rose lips, violet bob and restored toon shading.

<p align="center">
  <img src="docs/media/model-vr127-akari.gif" alt="Selectable production Akari with toon shading, attached lashes, teal optics and violet layered bob, speaking through every expression in four shared views" width="100%">
</p>

**Selectable as `akari`.** Starts in shaded Surface with her original layered bob.
This is a fresh capture of the integrated production player, not the older study.
[Design & references](docs/research/claire-anime-woman.md).

## Hairstyles

### Women / Onyx — Claire waves · Spiral curls

<p align="center">
  <img src="docs/media/hair-vr127-male-sharp-claire.gif" alt="Onyx demonstrating women's original Claire waves, speaking and turning in Surface and FaceMesh" width="50%"><img src="docs/media/hair-vr127-male-sharp-curls.gif" alt="Onyx demonstrating women's 48-lock spiral curls, speaking and turning in Surface and FaceMesh" width="50%">
</p>

### Men / Mark — Textured curls fade · Swept quiff fade

<p align="center">
  <img src="docs/media/hair-vr127-mark-curly-fade.gif" alt="Kestrel, the Mark model, demonstrating textured curls with skin-to-stubble faded sides in Surface and FaceMesh" width="50%"><img src="docs/media/hair-vr127-mark-swept-quiff.gif" alt="Kestrel, the Mark model, demonstrating a swept asymmetric quiff with faded sides in Surface and FaceMesh" width="50%">
</p>

Shared choices, not separate neural models. New Mark heads default to textured curls fade;
existing heads keep their choices.
The shared **Hair physics** checkbox adds anchored bending, delayed tips and
turning inertia to **Claire waves and Spiral curls only**. Both short cuts
stay completely rigid. Long hair settles without an ongoing animation loop.
The owner's latest follow-up doubles the current long-hair sway amount,
without speeding up its spring response.
[Measured off/on resource cost and limits](docs/chapters/10-desktop-overlay-and-gaze.md#secondary-hair-motion-with-a-measured-budget-vr-126)
are documented; the December8 long-only correction supersedes the earlier
shared sway. This remains secondary motion, not strand-collision simulation.

## Hair that settles · FaceMesh in motion

<p align="center">
  <img src="docs/media/showcase-vr127-physics.gif" alt="The same authored head turn with hair physics off and on, followed by bounded spring settling" width="50%"><img src="docs/media/showcase-vr127-xyz.gif" alt="Current FaceMesh talking and rotating through authored XYZ orientation with bright red mechanical irises" width="50%">
</p>

*December7 production draws with the deterministic showcase clock. The hair
comparison shows the earlier vr-126 sway, not the later long-only dynamics.
A silent10fpsGIF does not measure live display rate or resource cost.*

**Small print:** GIFs are silent sampled demonstrations, not live-FPS,
phonetic-accuracy or human-acceptance evidence. Seven selectable shapes use two
neural identities; Akari uses Claire, not a new Japanese speech model. Mouth transparency
requires explicit head-creation opt-in and only affects wide openings.
Nonvisual voice locks, naming, FIFO cancellation, Spotify restoration,
all-desktops pinning and maintenance are documented and separately qualified,
not proved by these animations.
Controls, limits, explicit local setup and recovery: [prototype guide](docs/prototype-guide.md).

</details>
