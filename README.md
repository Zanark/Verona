<p align="center">
  <img src="docs/media/gallery-vr36-facemesh-transparent.gif" alt="Verona speaks front-facing with red mechanical irises, explicit expressions and cyan dialogue captions" width="900">
</p>

<details>
<summary><strong>Explore Verona: seven faces and four hairstyles</strong></summary>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/branding/verona-lockup-dark.png">
    <img src="docs/branding/verona-lockup-light.png" alt="Verona: local voice, living faces" width="900">
  </picture>
</p>

# Verona

**[v1.1.0 - Choose a head. Share its voice.](https://github.com/Zanark/Verona/releases/tag/v1.1.0)** · Windows-local source release. [Release notes](docs/releases/v1.1.0.md) · [First public release](https://github.com/Zanark/Verona/releases/tag/v1.0.0)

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

**Current checkout additions:** custom glass head controls use translucent
layers and raised hover/focus lenses, not Windows acrylic. Compact head/model
details, duotone vector icons, a clear100%reset and a labelled **Verona Manager**
action keep the menu usable. Overlapping windows toggle Always on top; the
red trash button closes the head for every joined chat.
The wider Manager action keeps the shared glass edge without an oversized
glowing frame; its keyboard focus outline remains visible.
X dismisses only the panel; its dotted grip moves the head and panel together.
The opacity slider has a translucent glass thumb without replacing native input.
[Design and limits](docs/research/custom-glass-controls.md).

<p align="center"><img src="docs/media/head-controls-vr108.png" width="380" alt="Compact translucent glass controls with a restrained Manager edge, layered-window Always on top and red trash action"></p>

*Real isolated Electron capture with a synthetic head; no second face/audio
owner, desktop capture or cross-application blur claim.*

[Export an offline voice listening room](docs/prototype-guide.md#listen-to-every-installed-voice)
with one fixed sample per installed voice. Operator maintenance blocks normal
startup; retired head names cannot be silently recreated.
[Selected-window observation](docs/research/selected-window-observation.md) is
research only, not enabled desktop capture. These additions are not in v1.1.0.

## Meet the heads

**Seven selectable combinations, including Akari.**
Neutral and all ten emotions; four shared views. Opaque mouths by default.

### Aster · Rowan

<p align="center">
  <img src="docs/media/model-vr93-claire.gif" alt="Aster, original Claire, speaking through neutral and ten emotions in Surface, FaceMesh, FaceDot and UniformPolygons" width="50%"><img src="docs/media/model-vr93-mpfb.gif" alt="Rowan, native MPFB driven by Claire, in the same four views with current reduced effective emotion gain" width="50%">
</p>

Claire (`claire`) · Native MPFB with Claire motion (`mpfb`).

### Kestrel · Onyx

<p align="center">
  <img src="docs/media/model-vr97-mark.gif" alt="Kestrel, actual Mark network and topology, speaking with the new textured curls fade in all four views" width="50%"><img src="docs/media/model-vr93-male-sharp.gif" alt="Onyx, the sharp-jaw Claire sculpt, speaking in all four views" width="50%">
</p>

Mark (`mark`) · Sharp-jaw Claire sculpt (`male-sharp`).

### Vale · Linden

<p align="center">
  <img src="docs/media/model-vr93-reference-structure.gif" alt="Vale, stronger reference-shaped Claire, speaking through every emotion in four presentations" width="50%"><img src="docs/media/model-vr93-reference-shell.gif" alt="Linden, the historical subtle reference-shaped Claire retained for comparison, in four presentations" width="50%">
</p>

Structural Claire (`reference-structure`) · Subtle Claire (`reference-shell`).

### Akari

Teal eyes, attached lashes, rose lips, violet bob and restored toon shading.

<p align="center">
  <img src="docs/media/study-vr93-akari.gif" alt="Akari anime study with restored banded skin and hair shading, attached lashes, continuous lipstick and opaque-default mouth" width="100%">
</p>

**Selectable as `akari`.** Starts in shaded Surface with her original layered bob.
The GIF preserves the earlier study, not a new live-runtime recording.
[Design & references](docs/research/claire-anime-woman.md).

## Hairstyles

### Women / Onyx — Claire waves · Spiral curls

<p align="center">
  <img src="docs/media/hair-vr97-onyx-waves.gif" alt="Onyx demonstrating women's original Claire waves, speaking and turning in Surface and FaceMesh" width="50%"><img src="docs/media/hair-vr97-onyx-curls.gif" alt="Onyx demonstrating women's 48-lock spiral curls, speaking and turning in Surface and FaceMesh" width="50%">
</p>

### Men / Mark — Textured curls fade · Swept quiff fade

<p align="center">
  <img src="docs/media/hair-vr97-mark-curly-fade.gif" alt="Kestrel, the Mark model, demonstrating textured curls with skin-to-stubble faded sides in Surface and FaceMesh" width="50%"><img src="docs/media/hair-vr97-mark-swept-quiff.gif" alt="Kestrel, the Mark model, demonstrating a swept asymmetric quiff with faded sides in Surface and FaceMesh" width="50%">
</p>

Shared choices, not separate neural models. New Mark heads default to textured curls fade;
existing heads keep their choices.
The shared **Hair physics** checkbox adds bounded spring sway during head turns
and settles without an ongoing animation loop. Short cuts stay stiffer.
[Measured off/on resource cost and limits](docs/chapters/10-desktop-overlay-and-gaze.md#secondary-hair-motion-with-a-measured-budget-vr-126)
are documented; this is not strand-collision simulation. These gallery GIFs
predate the physics addition.

## FaceMesh in motion

<p align="center">
  <img src="docs/media/gallery-vr36-facemesh-xyz.gif" alt="FaceMesh talking and rotating through its XYZ orientation range with bright red mechanical irises" width="100%">
</p>

**Small print:** GIFs are silent sampled demonstrations, not live-FPS,
phonetic-accuracy or human-acceptance evidence. Seven selectable shapes use two
neural identities; Akari uses Claire, not a new Japanese speech model. Mouth transparency
requires explicit head-creation opt-in and only affects wide openings.
Controls, limits, optional voices and recovery: [prototype guide](docs/prototype-guide.md).

</details>
