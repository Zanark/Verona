# Prototype media receipt

## Milestone 2: current production gallery (vr-127, 7 December 2026)

[Current compact provenance](gallery-vr127-provenance.json) inventories all
**19 newly authored public GIFs**. Every README GIF now uses the `vr127`
epoch; the branding image is unchanged. Earlier receipts below describe
their original inventories, not the current front page. The19GIFs total
147,323,230bytes; expanding the complete animated gallery is intentionally
media-heavy. No claim is made that GIFs are a memory-efficient player format.

The capture boundary is the actual production renderer and explicitly
labelled production UI, not the user's desktop or current speaking head:

| Surface | Fresh evidence | What it does not prove |
|---|---|---|
| Seven selectable models | `model-vr127-*.gif`: neutral plus ten explicit expressions, four matching-time presentations, fresh fixed synthetic Kokoro speech | Seven trained identities, Japanese speech, phonetic or human likeness acceptance |
| Four hairstyles | `hair-vr127-*.gif`: original waves/48-lock curls on Onyx, both short fades on actual Mark, Surface/FaceMesh turns | Collision-correct strands or a runtime gender restriction |
| First hero and separate XYZ | `showcase-vr127-hero.gif` / `-xyz.gif`: front-facing red optics, fictional dialogue/cyan phrase captions; separate authored rotations | Audio-in-GIF, word-aligned subtitles, physical gaze or live display FPS |
| Shared appearance/views | `showcase-vr127-appearance.gif` / `-views.gif`: brows, extra glow, independent-eye fade and four production presentations | Emotional vocal prosody, separate networks per view or calibrated brightness |
| Hair dynamics | `showcase-vr127-physics.gif`: same authored turn, off then on, followed by settling | The resource benchmark; use the separately measured chapter10 workload |
| Manager | `showcase-vr127-manager.gif` / `-resources.gif`: sharing, top-level Close, workspace/Appearance, eight graphs and expanded/narrow views | Live machine measurements; these are held states over deterministic API fixtures |
| Native controls | `showcase-vr127-controls.gif`: actual popup and original synthetic-head opacity IPC over an authored checkerboard | Cross-app blur, desktop sampling or a passing complete native regression suite |

Voice/style locks, FIFO admission/cancellation, sparse profile timing, stateless
names, watchdogs, Spotify restoration, lifecycle delivery, actual OS pinning
and geometry-aware window sizing are nonvisual or platform state. Their
contracts and separate qualification belong in
[chapter12](../chapters/12-second-milestone.md), [chapter10](../chapters/10-desktop-overlay-and-gaze.md)
and the [operating guide](../prototype-guide.md); no animation is offered as
proof that those side effects occurred.

### Method and reproducibility boundary

`scripts/model_gallery.py` owns one temporary unused Kokoro voice and one
reused speech worker, then closes its isolated server/Electron profile. Each
model generates all11conditions for "Hey, how are you?" at bounded0.6strength
and shared4xgain; Rowan retains its current reduced effective gain. Only Mark
selects Mark's network/PCA. Akari is freshly captured through the integrated
production player, not relabelled study frames. No existing head is replaced,
revoiced, driven or recorded.

`scripts/model_gallery.cjs` and `scripts/milestone_showcase.cjs` sample at10fps.
The source motion remains30fps. The explicit deterministic showcase clock and
visible-document seam exercise the production hair spring in a hidden
offscreen fixture, without changing production scheduling. Every model tour
keeps its complete18.37second encoded timeline, each hair loop3.34seconds;
the hero keeps6.96seconds. Features keep their10/12second tours.
These centisecond GIF durations are sampled authoring boundaries, not exact
speech-duration or real-time-rendering claims.

Two encoding stages retain independently decoded timeline checks: raw
capture to parent GIF, then parent GIF to responsive public-size GIF. Shared
palettes sample full-resolution first/middle/last frames rather than a tiny
midpoint thumbnail. That distinction matters: an earlier technically valid
encoding erased thin red irises from the palette. Exact decoded equality
against an already quantized image did not detect the visual loss. Thin
optics/palette regressions and representative image review complement the
timeline checks; neither is human acceptance.

Inference/capture uses the prepared CPU Python. Encoding uses a separately
available image-capable Python with Pillow; Pillow is not silently added to
the runtime environment. Example authoring commands, after explicit local
asset/tool preparation:

```powershell
.\.local\cpu-env\Scripts\python.exe -m scripts.model_gallery --model akari --milestone-two --output .local\qualification\YOUR-NEW-RUN\akari
python -m scripts.model_gallery --encode --output .local\qualification\YOUR-NEW-RUN\akari
```

Repeat capture for the explicit seven models in separate new directories.
`scripts.milestone_media` consumes their verified receipts, adds the separately
captured production-UI states and writes one new output directory; its
`--claire-capture` selects an explicitly retained Claire candidate. Public
provenance carries hashes/conditioning/coverage, never capabilities, raw PCM,
private identities or machine-local profile paths.

### Failure and review boundaries

Earlier conditional-control capture failures, missing-image-library failure,
unavailable native display capture and superseded color-palette candidates
retain compact receipts and review evidence in ignored local qualification
output. Raw generated payload retention is separate: the December8 cleanup
prunes reviewed indexed PNG sequences to first/middle/last samples and removes
fixed-synthetic gallery motion/audio when receipts and encodings survive.
Byte-identical qualification copies were removed only against a retained
public/report original. All19current public GIFs and their provenance remain
exact. Historical capture/encoding commands therefore need a new capture
directory; a surviving receipt does not promise its full old raw input exists.
Candidate runtime snapshots, installed assets/tools, reports and frozen books
were excluded. See vr128 and chapter12 for measured cleanup evidence.

The corrected Manager run uses
explicit offscreen painting and passes its complete existing UI assertions.
The native menu's separate full run fails a thumb-alpha assertion in this
environment. `--showcase-only` confirms production popup/IPC states and records
`captureOnly:true`; it explicitly skips the later alpha/focus/accessibility/
closure checks rather than changing their thresholds.

Representative contact sheets cover every public asset; source-to-GIF timing
is mechanically checked across every sample, not manually watched frame by
frame. The README retains its large first hero and one initially closed
disclosure, with borderless adjacent50%pairs and100%solos at natural aspect.
Actual GFM at1200/768/390px with retained public GitHub CSS is the layout fixture;
eight half-width pairs and two full-width solos have natural aspects, no
overflow/borders, and no page errors or external requests. This is not a claim
to have driven a signed-in GitHub browser or established aesthetic acceptance.
Frozen releases, historical media receipts and local PDF editions are unchanged.

## Translucent compact controls (vr-108)

`head-controls-vr108.png` is the actual380x243Electron popup over a synthetic,
owned checkerboard, captured as `hover-owned-backdrop.png` by
`tests/test_head_menu.cjs`. No desktop image, live face/audio, private head name
or external icon/font asset is included. The visible backdrop demonstrates
transmission, not desktop blur. The Always on top icon is shown off.

Local receipt: `.local/qualification/glass108-13/menu-report.json`.
Normal header contains only14pxhead name/model; original duotone vectors,
layered windows, glass slider, red trash and a raised non-intercepting hover lens retain
their accessible names. Actual trash closes the synthetic original window;
X/Escape/blur only dismiss the popup. The dotted strip moves the owned head
and panel together. Sampled panel alpha is0.1490; selected
white-backing text ratios are5.83/5.79/13.01, not a complete contrast audit.
The owner's latest reference restores the original thumb translucency without
the extra15%reduction, preserving gradients, rim/shadows and local blur.
Sampled thumb/backing alpha is0.7451/0.3294, not standalone thumb opacity.
Native CDP geometry confirms a28x28circle with50%border radius.
The clear-centre glass108-11and reduced-opacity glass108-12candidates are
superseded, not the chosen appearance.
Earlier failures remain retained, including contrast and unsettled preferred-
size assertions. This supersedes vr106's current presentation, not its
historical receipt or a claim of owner approval/release.

## Custom glass controls (vr-106)

`head-controls-vr106.png` is an actual380px-wide alpha-preserving capture of
the production HTML/CSS/renderer in the isolated Electron controls fixture.
The synthetic head has no face/audio/model, private identity or desktop image.
Source: `tests/test_head_menu.cjs`; retained local receipt:
`.local/qualification/glass106-04/menu-report.json`. The fixture's original
player owns zoom/opacity/pin; a controlled child-launch seam exercises Manager
outcomes without opening a user's browser. The PNG documents authored optical
layers, not Windows acrylic, cross-app blur, human approval or a released build.
Chapter10 retains this historical image; the vr108 README used its successor. Earlier gallery counts
below remain historical inventories.

## Curated named-head front page (vr-97)

[Current provenance](gallery-vr97-provenance.json) inventories five new GIFs:
the Mark/Kestrel four-view overview, two Mark men's fades, and original waves/
48-lock Spiral curls on actual Onyx for the women's examples. Existing vr93
motion/audio hashes are reused with the correct model/adapter, not regenerated
or passed through the sculpt twice. The overview keeps30.25seconds; each hair
loop keeps5.5seconds of Surface/FaceMesh speech and60degree turns both ways.
All source/parent and parent/public samples match at their decoded times.
The five public previews total20,189,094bytes.

The README now embeds13GIFs/14images: six uniquely named production head
combinations, Akari inline but review-only, four hair demonstrations, and the
preserved hero/XYZ pair. Supplied-GLB cards are removed from the README only;
their local reports, source credits, public study GIFs and original receipt
remain. No photograph is copied into public media. This is curation, not an
installation, accepted likeness or runtime gender restriction.

Eight obsolete Mark/hairstyle GIFs leave the current media tree. Their exact
historical bytes remain in [v1.0.0](https://github.com/Zanark/Verona/tree/v1.0.0/docs/media);
the vr80/93 receipts retain their original inventories/hashes, not rewritten
as if current captures existed then. Frozen releases/books are unchanged.
Current geometry is stylized, static and bounded, not photographic hair physics.

Actual GFM/GitHub CSS is qualified at1200/768/390px: five borderless half-width
pairs, two full-width solos, natural aspects/no overflow/errors/external requests,
hero first and one initially closed disclosure. Wide/narrow screenshots are
agent-reviewed. The final serial appearance suite preserves original/native
pixel baselines, selected-only resources and both blink cadences; an earlier
concurrent-encoding cadence failure remains in its own report.
After exact timeline checks,1,064owned raw PNGs/one closed profile are removed,
recovering350,019,015bytes. Parent GIFs/motion/contact sheets and compact/failed
receipts survive; the eight obsolete public GIFs account for39,323,887more bytes.

## Historical all-model front page (vr-93)

The [current gallery provenance](gallery-vr93-provenance.json) inventories
seventeen newly rendered GIFs: six selectable heads, seven separately labelled
review studies and all four shared hairstyles. The README embeds those
seventeen plus the preserved front-facing captioned hero and separate XYZ
demo. Both historical hero captures remain explicitly identified in the
receipt, not relabelled as fresh.

Six selectable-head overviews use fresh local synthetic Hazel inference:
neutral plus all ten expressions, the same sentence, four matching-time
presentations, current Mark hair defaults and Rowan's current effective gain.
Each overview retains the complete30.25-second tour. Akari reuses the pinned
archived motion and latest attached-lash geometry with restored cel lighting;
its32.5-second timeline includes rest/turn/blink and all ten emotions.
The six GLB studies use latest retained geometry/derived motion and fresh
opaque-default rendering, each7.5seconds. No source GLB is distributed.

Four5.5-second hairstyle loops reuse the new Mark Happy motion, independently
verifying both motion and same-sentence audio hashes before drawing Surface
and FaceMesh with authored yaw. Original waves,48-lock curls, quiff and side
part remain intact. This is not new hair physics or per-frame generation.

Parent encoders decode and compare every captured sample. Public-size
encoders then resize, use a shared256-color palette and independently compare
every decoded parent sample at its exact time; no phrase/frame interval is
trimmed. Exact dimensions, durations, source hashes and bytes are in the
receipt. These are silent sampled previews, not live60fps, listening,
phonetic/anatomical acceptance or seven newly installed models.

The new report uses original opaque mouth surfaces throughout: transparency
is default-off, not an added black cavity. Lighting, perspective and inherited
expressive asymmetry remain visible. Review-only models are not owner-selected.
Capture uses serial hidden sandboxed windows, capability-protected loopback,
private profiles/cache and synthetic inputs; no running head is driven,
restarted or reconfigured. Frozen books and prior receipts remain unchanged.

Actual GFM with retained GitHub CSS passes1200/768/390px:20images/19GIFs,
eight half-width pairs/two full-width solos, hero first/one closed disclosure,
natural aspects and no borders/tables/overflow/page errors/external requests.
This is a representative local980px content fixture, not signed-in GitHub
chrome. Its initial Windows-codec error is corrected in a retained UTF-8 retry.
After verification,3,324new raw PNGs and four closed disposable profiles were
removed (1,118,036,084bytes); public/parent GIFs, latest motion, geometry,
reports, contact sheets and failure/cleanup receipts remain.

### Supplied GLB source credits

Lyra/Elara derive from
[Stylized Anime Female Head](https://sketchfab.com/3d-models/stylized-anime-female-head-e8d04325a74e46a98a6494abe721a8b2)
by [Rodesqa](https://sketchfab.com/rodesqa).
Mira/Selene derive from
[free_basemesh_head_woman](https://sketchfab.com/3d-models/free-basemesh-head-woman-3f0007b44b3e4b8d851c4395b60f4a42)
by [mono](https://sketchfab.com/michela.000).
Neris/Thalia derive from
[Head_Woman_basemesh](https://sketchfab.com/3d-models/head-woman-basemesh-f62bfd9c3ad047e08cd932fef6c40dc6)
by [mono](https://sketchfab.com/michela.000).
All three are [CC BY4.0](https://creativecommons.org/licenses/by/4.0/);
public Sketchfab metadata and embedded credits were verified for the earlier
study and are retained in the current provenance. Modifications: coordinate
alignment, derived fit surfaces, Claire-driven deformation or structural
hybrid, common clay shading and GIF capture. Original GLBs stay local and
unchanged. Akari's sculpt/hair/details are original Verona procedural work,
not copied VRoid/Rain/reference-image assets.

## Current Mark short-hair previews (vr-80)

[Mark provenance](mark-vr80-provenance.json) records three new actual Mark
production-renderer GIFs. The960x1080 overview shows neutral plus all ten
single emotions in all four views with the new default quiff/hair visible.
Its30.25-second tour preserves the synthetic Hazel greeting, strength0.6/4x
and matching timestamps; Surface alternates its two materials.
Each600x680 hairstyle loop replays the same native Happy clip in shaded
Surface then FaceMesh with authored plus/minus30-degree yaw, lasting5.5s.
These are silent10-fps samples of30-fps source motion, not live playback.

All420palette-converted source samples match independently decoded GIF
timelines, including duration/loop/motion; lossless deltas yield360encoded
frames. The three files total19,576,078bytes (about18.7MiB). Actual Mark
passes24repeated short-style/view hide/restore checks with zero WebGL errors
and no unlit normal slots. A separate synthetic WebGL fixture checks stable
GPU bytes per view/style, not actual Mark process memory.

Initial script parsing failed before capture; preflight now runs before model
work. The next technically passing images were rejected as an oversized
helmet, leading to native upper-skull fitting instead of the long-hair sphere.
The capture's degree/radian yaw error was also corrected. Final representative
front/three-quarter, FaceMesh and neutral/Happy overview contact sheets were
agent-reviewed, not every frame or independent listening.

The README now embeds27GIFs: Mark's overview is replaced, two short-style
previews added. Its branding, speech hero, other five model previews and both
long-style turntables are unchanged. Existing media and releases are retained;
the vr-67 Mark GIF below is historical rather than silently overwritten.
Capture uses a private engine/cache/server/disposable profile; cleanup passes
and no live manager/head is driven or restarted. No owner approval, identity/
phonetic accuracy, hair physics, runtime FPS or memory-saving claim is made.

## Earlier six-model / four-view gallery (vr-67)

[Six-model provenance](model-vr67-provenance.json) records six new actual
960x1080 production-renderer GIFs, one per selectable model. Each contains
the same 30.25-second synthetic Hazel greeting tour: neutral and ten single
emotions, strength0.6/4x, four presentations at matching audio timestamps.
Surface alternates transparent polygons and shaded color/makeup. Native
MPFB and actual Mark now show all four views, not a wire-only/report label.

All 1,848 source samples match their independently decoded encoded timelines;
lossless deltas merge holds into 1,483 encoded frames. Source hashes are
identical across the six captures. They include the corrected native scalp
clearance for both original waves and generated curls. The rejected first
MPFB/Mark captures exposed scalp protrusions and remain private diagnostics.
Representative happy composites for all six and native neutral/cheekiness
samples were viewed, not every frame or independent listening.

The six files total **111,123,289 bytes** (about106.0MiB). These silent10-fps
publishing previews are intentionally large, not runtime FPS/memory evidence.
A collapsed disclosure is not lazy-loading or a media-memory guarantee.
Historical media files and their distinct receipts remain unchanged.

At vr-67 the README embedded **25 GIFs and two PNGs**. Its approved hero and complete
motion-demo section remain byte-for-byte unchanged. Actual authenticated
GitHub GFM with retained public GitHub CSS passes1200/768/390px layout checks:
six dedicated full-width model GIFs, natural aspect ratios, no tables,
borders or horizontal overflow. This is the isolated representative980px
content container, not a screenshot of signed-in GitHub chrome.

## Historical five-model gallery (vr-60)

[Five-model provenance](model-vr60-provenance.json) records five new
960x1080, 30.25-second production-renderer GIFs. Each speaks the fixed synthetic
Hazel greeting through neutral and all ten single emotions. The four
Claire-family models show Claire, FaceMesh, FaceDot and UniformPolygons at
matching timestamps; Claire's material alternates across emotions. Native
MPFB shows only its actual manager-selectable wire view, with bounded 0..1
transferred controls. Mark remains report-only.

Every palette-converted source sample independently matches the decoded GIF
timeline, including duration, looping and motion. Lossless transparent delta
encoding retains all samples while avoiding full-canvas replacement frames.
Representative happy frames for all five models and wide/narrow final README
captures were visually reviewed, not every frame or independent listening.
Capture-time source hashes remain exact; a later native startup-order correction
only initializes the reduced-motion checkbox before publishing agent controls.

The five files total **86,856,944 bytes** (about 82.8 MiB), individually
10.7-19.4 MB. They are intentionally large, silent 10-fps publishing previews,
not live FPS or memory benchmarks. Opening a README can transfer/decode media
even inside a closed disclosure; its collapsed appearance is not lazy-loading
or a memory-saving guarantee. Historical GIF files are retained unchanged.

The current README embeds **24 GIFs and two PNGs**, including the new original
logo and unchanged talking hero. The complete motion-demo section remains
byte-for-byte unchanged. Actual authenticated GitHub GFM plus retained public
GitHub CSS in an isolated browser passes 1200/768/390px layout checks: five
dedicated full-width model GIFs, natural aspect ratios, no tables/borders or
horizontal overflow. This is a representative 980px content container, not
signed-in GitHub chrome. Capture/layout servers and profiles are agent-owned.

## Historical retirement boundary (vr-55)

The owner withdrew the armored character. Its five tracked image/GIF files,
dedicated captures and mixed robot-bearing overview images are deleted.
The then-current README retained five model choices, four presentations and
38 GIFs/one PNG. Original capture receipts below remain historical, including
their counts/hashes; their retirement metadata explains intentionally absent
assets. They are not instructions to restore the removed character.

## Historical M1 six-head gallery and controls (vr-52)

[Milestone provenance](milestone-v0.1.0-provenance.json) records six fresh
actual-renderer greeting loops from runtime
`d7897633ea0994817a2c3008e60a9fe2ab90df6c`, two byte-identical verified Mark
study excerpts, current MPFB menu states and a connected actual manager PNG.
The README embeds40GIFs/onePNG;31older GIFs are retained unchanged, including
the approved hero, both current hairstyles and all ten emotion controls.
The old menu/screenshots remain historical files, no longer inline.

Each current choice uses "Hey, how are you?", Happy0.6/4x source, small authored
yaw, a clearly distinct solid mesh tint and original other feature colors.
Native MPFB fitting bounds its controls to0..1. No source expression, geometry,
shader or runtime setting default was changed. A capture-only read-only renderer
getter and synchronous audio-time redraw select samples, not new motion.
The Mark neutral/rest loops use its separate native-derived model, native1x,
and remain report-only. The MPFB menu loop alternates two vr-50 actual WebGL/
production-DOM captures over a dark composite; it is not OS-pinning footage.

All281new encoded frames match the complete palette-converted source timelines,
looping/duration/motion checks. The six-model contact sheet and actual connected
manager composition were visually inspected, not every animated frame.
The first manager PNG was rejected as stale first-paint despite ready DOM.
Run02 waits for live connection/font readiness/two animation frames; its empty
inventory is real and the example name is unsubmitted, not a fake live head.
Source captures/raw frames/logs stay in ignored local qualification output.
No independent listening, model-accuracy or new likeness acceptance is asserted.

76CPU regressions pass at the release gate; unchanged runtime retains vr-50
native/browser qualification without pretending it was all rerun. Actual
GitHub-rendered Markdown is checked separately for closed disclosure, media
loading, mobile/wide layout, equal pairs and natural aspect ratio.

## Historical complete feature gallery (vr-36)

[Current feature provenance](gallery-vr36-provenance.json) covers twenty fresh
`gallery-vr36-*.gif` loops and two fresh interface PNGs, captured from runtime
`7735e0f436190cb9ef4ca2b05b2ab949362b0fd5`.
The README then embedded32GIFs/twoPNG:20fresh feature loops plus the12byte-identical,
same-runtime emotion GIFs below. Five older comparison/preview GIFs remain
historical links. No earlier media file is overwritten or deleted.

The new huge [talking hero](gallery-vr36-facemesh-transparent.gif) is800x920,
321frames/26.59s, zoom0.95, with an82px minimum face edge margin.
It keeps the nine authored phrases and cyan captions inside the same frames.
Every fresh expressive generation selects4x; FaceMesh selects glowing centers
and bright spokes. Robot optics remain cyan. Neutral speech is unamplified;
non-reader feature speech selects Happy/strength0.4. App defaults stay2x/combined.

All967new frames independently decode with exact source-alpha threshold,
dimensions/delays, changing content and zero ghost pixels. Decoded samples
from all20groups were viewed over dark/light, plus a native decoded hero frame
and both interface screenshots; not every-frame visual review. The12retained
emotion GIFs retain their original924-frame checks and exact source/media hashes.
No new native optical run: the renderer is unchanged.

Actual GitHub-rendered Markdown with captured GitHub styles passes hidden,
disposable Edge layout checks at1200/768/390px:34images/32GIFs,12equal/top-aligned
pairs,8centered solo GIFs, aspect preservation and no overflow.
Only the huge hero is visible before expanding the single default-closed
section; all ten emotions plus neutral are inside it. Closed desktop/mobile
samples were viewed. This is local representative layout, not a live GitHub
browser screenshot. Capture/layout owners and profiles are cleaned; no user/
sibling app/device is driven. No runtime/default/model/dependency/voice change,
mixture preview/API, release, book edition or new accuracy/listening acceptance.

## All ten unique emotions plus neutral (vr-35)

[Overview GIF](emotions-all.gif) / [receipt](emotions-all.json):720x840,
462frames/30.25s. Eleven individual42frame/2.75s loops and their same-name JSON
receipts: [neutral](emotion-neutral.gif), [amazement](emotion-amazement.gif),
[anger](emotion-anger.gif), [cheekiness](emotion-cheekiness.gif),
[disgust](emotion-disgust.gif), [fear](emotion-fear.gif), [grief](emotion-grief.gif),
[joy](emotion-joy.gif), [out of breath](emotion-outofbreath.gif),
[pain](emotion-pain.gif), [sadness](emotion-sadness.gif).

Owner selects unique-only, not combinations. All use glowing centers/bright
spokes, identical synthetic Hazel greeting/audio, native detail, zoom0.85 and
fixed camera/timestamps. Emotional strength0.6/gain4; neutral remains unchanged.
Eleven actual UI/model generations produce83motion frames each and distinct
motion hashes, with exact one-channel conditions and retained implicit style.
Measured gain3.9999822088..4.0000227723; maximum reconstruction coordinate
error0.001024074cm at0.0019414421cm quantum, including Float32/Int16 rounding.

Individuals are exact captured-frame/shared-palette slices of the overview.
All924encoded frames independently decode with exact alpha threshold,
dimensions/delays, cyan captions, changing content and zero ghosts.
Overview342distinct states; individuals31each except grief32. Minimum
face-canvas margin98px. Two decoded samples per state were viewed on both
dark/light backgrounds, plus native pain. Not every-frame visual review.
Anger/pain naturally hide hot centers in all42sampled frames; spokes remain
visible. Other states retain visible hot centers. The unchanged eye shader
reuses explicitly labelled vr-33 native qualification, not a new optical run.

The local twelve-image preview passes hidden disposable-browser decode,
1440px equal/top-aligned pairs,600px stacking, no overflow and light-background
checks. All owned hosts/profiles cleaned. Captures mute audio and never drive
user/sibling apps/devices. No owner/listening/semantic/phonetic acceptance,
model/dependency/release/book edition or mixture API. App defaults unchanged.
At vr-35, README had37GIFs/twoPNG; original hero remained first and all other content
is inside the single default-closed disclosure. All previous media is unchanged.

## Current comparison pairs: corrected eyes at4x (vr-33)

| Comparison | Left | Right |
|---|---|---|
| Emotion deformation | [2x GIF](comparison-emotion-2x.gif), [receipt](comparison-emotion-2x.json) | [4x GIF](comparison-emotion-4x.gif), [receipt](comparison-emotion-4x.json) |
| Glowing centers,4x emotion | [Bright spokes GIF](comparison-eyes-spokes.gif), [receipt](comparison-eyes-spokes.json) | [Bright rings GIF](comparison-eyes-rings.gif), [receipt](comparison-eyes-rings.json) |

All four are actual720x840/210frame/13.75second transparent loops, sampled15fps,
with identical Hazel greeting, expression strengths, camera zoom0.85 and
timestamps. The two corrected optical variants share the exact same4x motion
bytes, also matching the retained4x emotion GIF. Both retain glowing centers,
with brighter selected structures; the opposite structure stays unlit.
The fresh2x reference also has exactly the delivered vr31 motion bytes;
only its matched wider framing/labels differ. The original vr31 GIF remains
byte-for-byte unchanged. Neutral motion is identical at2x and4x.
At vr-33, README:25GIFs/twoPNG; original centered hero first, everything else
inside one default-closed disclosure, with the two new equal/top-aligned pairs.

The corrected pair's420frames independently decode with exact source-alpha
threshold, dimensions/delays, cyan captions, changing content and zero ghost
pixels. Both have155distinct decoded states. Hot centers are visible in168
frames of each;4x strong lids occlude them in42frames, matching the retained
combined4x sequence. No emission is forced through skin.
The earlier emotion pair remains byte-for-byte unchanged, retaining its
original all420frame qualification and159/155distinct decoded states.
Decoded five-expression samples and enlarged eye details were inspected over
dark/light backgrounds. This is agent sample review, not owner acceptance.

Actual real-model packed-coordinate gains are1.99997..2.00000 and
3.99998..4.00003, with maximum coordinate error below0.001017cm including
Float32/Int16 rounding at0.001942cm quantum. All five emotions retain at least
98px face-canvas edge margin. Corrected hidden production-native01 verifies
selected ring/spoke red excess237vs5 in both eyes, compared with166vs5 before;
red peaks are about243 instead of170. All45 hot-center pixels and their RGBA
values match combined mode exactly. No new buffers; combined optics restore
byte-for-byte. The fixture measures red minus max(green,blue), avoiding the
earlier cyan-wire misclassification.

The corrected local comparison page also decodes both GIFs in a disposable hidden
browser, with equal paired layout at1440px, stacked layout at600px, no overflow
and working light background. All capture/check hosts and profiles cleaned;
no user/sibling profile/window/device driven. No new dependency/model/release,
book edition, listening, live-cadence, realism or phonetic-accuracy acceptance.

## Previous expression and pupil-glow preview: vr-31

[`expression-glow-preview.gif`](expression-glow-preview.gif) is a new actual
720x840 transparent capture:720-square face plus120px cyan labels/phrase,
210frames/13.75s at sampled15fps. Neutral/happy/sad/surprised/angry each say
the same synthetic Hazel greeting. Non-neutral strength is0.6 with2x
neutral-relative deformation; neutral stays unchanged. The bright center/red
corona is distinct from the original dimmed rings, not fullscreen bloom.
That delivery brought the README to21GIFs/twoPNG; its approved opening hero
and previous gallery remain, with the centered preview inside the closed section.

[`expression-glow-provenance.json`](expression-glow-provenance.json) records
the exact runtime/Git/media/210original PNG hashes, frame delays, labels,
voice settings, real-model audit and independent decode results. All four
measured neutral-relative gains are1.99997..2.00000 after position rounding;
neutral motion is byte-identical to its unamplified reconstruction. This is
numerical skin-deformation evidence, not perceived emotion or phonetic accuracy.
Both hot centers survive all decoded frames, minimum6/5 bright pixels. Every
frame has matching binary alpha/dimensions/delay,156distinct decoded states,
no ghosts and cyan captions. All five decoded expression samples were inspected
over black/white, plus a native-sized decoded frame and3x eye-detail crop.
This is sample visual review, not owner approval or listening acceptance.

Hidden sandboxed production renderer, disposable profile, separate loopback/
RAM/cache/synthesis and synchronous canvas reads reuse the existing capture
boundary. Follow/pin off, speech muted; all owned hosts/profiles cleaned up.
Media01's tight neutral framing correctly failed when doubled surprise reached
the upper margin. Media02 recaptures every frame with80%rest-height fit; every
expression keeps at least32px edge margin. No runtime fit bound was relaxed.
The same existing encoder uses255visible colors/transparent index0, source
alpha128 threshold, full-size disposal2 and infinite looping. Runtime never
loads this GIF. No new dependency, model, release or book edition.

## Approved previous gallery snapshot: vr-29, including vr-30 robot

After their in-app review, the owner explicitly approved the current appearance
and requested updated screenshots/GIFs, robot coverage and a push. The old pause
is resolved. That delivery embedded **20GIFs and two interface PNGs**. Only its
huge centered captioned hero precedes a single default-closed`details`; the
title and everything else, including the separate XYZ loop, are inside.

[`two-styles-red-mesh-provenance.json`](two-styles-red-mesh-provenance.json)
records all22 file hashes, exact runtime source hashes/normalized Git blobs,
original PNG hashes, poses, voice settings, expression inputs and frame delays.
The unchanged runtime base is`f4bcdca27b54ac068d77135f6f0c0f5bb5c46236`.

| Files | Current content and timing |
|---|---|
| `gallery-facemesh-transparent.gif` |800x920:800-square transparent face plus120px cyan caption area;321frames/26.59s; nine real explicitly conditioned dialogue clips |
| `gallery-facemesh-xyz.gif` |640square;72frames/6s; sampled speech and signed X/Y/Z view rotations |
| `gallery-robot-speaking.gif` |720square;96frames/8s; original blue/silver rigid armor, cyan optics and speech-driven articulation with authored turns |
| `gallery-hair-{claire,curls}.gif` |640x664;48frames/4.8s each; matching turns, full bust/reference color/80% zoom; curls actually has48 locks |
| `gallery-view-{claire,facemesh,facedot,uniform}.gif` |640x664;36frames/3s each; manual turns of a paused speech pose; Claire selects reference color/makeup |
| `gallery-matching-{facemesh,facedot,uniform}.gif` |640x664;36frames/3.6s each; optional48-lock curls in matching wire/dot/grid |
| `gallery-pattern-{facedot,uniform}.gif` |640x664;8discrete control samples/4s each; maximum demonstrated gap65%, actual control still0-80% |
| `gallery-cursor-{eyes,head}.gif` |640x664;32samples/3.2s each; synthetic pointer states inside the owned renderer |
| `gallery-jawline.gif`, `gallery-zoom.gif` |640x664;12samples each,6s/4s; actual neck/zoom control states |
| `gallery-colors.gif` |640x664;24frames/4.8s; actual color/grayscale states with48-lock curls |
| `gallery-overlay-controls.gif` |640x800;two native collapsed/expanded states/2s, binary transparency |
| `gallery-overview.png`, `gallery-robot-overview.png` |1280x1100 actual current native interface/paused generated speech; not full-page scroll captures |

FaceDot previews choose0.75x density/20% gap for legibility; app defaults remain
1x/0%. All GIFs repeat silently; voice stays in the application, not the gallery.
The hero's neutral/happy/angry/surprised/sad phrases are actual separate local
generation inputs, not inferred emotions. Cyan RGB(77,232,219) captions live in
the same frames and follow real phrase durations rounded to centiseconds;
no separate HTML loop, word-level alignment or continuous one-take claim.
Fictional direct-address horror dialogue adds no face-capture capability.

Capture uses a hidden, sandboxed production Electron renderer with its real
preload, muted Hazel, pin/follow disabled and separate loopback/RAM/cache/
synthesis/profile owners. No user/sibling window, profile, cursor, camera or
microphone was driven. Canvas reads synchronously redraw first; native UI reads
settle the compositor with three captures, avoiding its previous-state image.
Only owned canvas/UI pixels are exported. All owned processes stopped and
disposable profiles were removed.

The existing local encoder uses255 visible colors plus transparent index0.
Source alpha below128 becomes transparent, higher coverage opaque; GIF cannot
preserve partial-alpha antialiasing/glass. Full-size disposal2 frames avoid
ghosts. All967 encoded frames were independently decoded and compared to their
original alpha thresholds, dimensions/delays and changing content. Decoded
samples of every GIF/all nine hero phrases were visually reviewed over light/
dark, plus both native PNGs. This is sample review, not every-frame visual
approval, a new cadence measurement or independent listening/phonetic acceptance.

Actual GitHub GFM output/public CSS passed owned local browser checks at
1200/768/390px: default closed, only hero outside, seven equal/top-aligned pairs,
six centered solo GIFs, natural ratios and no overflow. Closed/narrow and
hair-pair screenshots were inspected; this is not signed-in GitHub chrome.
Capture/layout fixture failures and corrected native compositor lag remain
recorded privately and in chapter09. The deliberately GIF-heavy gallery can
load slowly. No runtime source, dependency, model, release or book edition changed.

Older receipts below describe **their original versions**, not current hash or
file-existence promises. Immutable releases remain historical; nine rejected
hair payloads stay removed. Runtime never loads documentation GIFs.

## Historical vr-27 layout and transparent hero correction

The README remains **23 GIFs and one interface PNG**, now opening with
[`gallery-facemesh-transparent.gif`](gallery-facemesh-transparent.gif):
the actual front-only FaceMesh speaking synthetic "Hey, how are you?" with
Hazel defaults. It is 640x640, 33 audio-timeline samples over 2.75 seconds.
[`facemesh-hero-provenance.json`](facemesh-hero-provenance.json) records exact
source/media/frame hashes and capture/encoding boundaries.

The browser renderer requests an opaque WebGL context. This capture instead
uses the real alpha-enabled native renderer in a disposable, never-shown
Electron window, with native follow disabled, pin off and speech muted. The
capture-only owner suppresses `window.show`; it does not change production
code, preload, sandbox, speech, model or dependencies. Raw canvas PNGs follow
synchronous redraws at audio-clock positions, without toolbar or page labels.
The isolated capability server, numeric cache, synthesis workspace and profile
are agent-owned; all owners stopped and the profile was removed.

The installed local encoder reserves palette index0 for transparency and up to
255 visible colors. Source alpha below128 becomes transparent; higher coverage
becomes opaque. GIF has **binary**, not smooth partial transparency. Full-size
frames use disposal2/transparent background to prevent trails; no black/color
keying or matte removal. Independent Windows decoding checked every frame's
alpha against its original PNG threshold, all dimensions/delays and changing
pixels: 33 frames, 25 distinct decoded frames, no mismatched/ghost pixels.
Four decoded samples were visually reviewed over white and black; this is not
every-frame visual approval, independent listening or phonetic acceptance.

Every standalone README GIF is centered, including Braided crown spanning both
columns. Paired previews use equal-width cells and identical360px image widths
with natural aspect ratios. Separate shared heading rows prevent wrapped long
titles from pushing one preview down on narrow screens. The old long final-cell
paragraph no longer squeezes the left column. Existing hair media retain their
exact common turn sequence, timing, complete silhouette and style-specific fit
margins; independent GIF downloads are not synchronized playback.

GitHub-rendered HTML with current public GitHub CSS was measured in an owned
local representative container at viewport widths1200/768/390: ten equal-width,
top-aligned pairs, three centered solo GIFs, correct aspect ratios and no page
overflow. Wide problem-row and narrow hero screenshots were visually inspected.
This fixture is not a screenshot of GitHub's signed-in chrome. A first exact-tag
assertion missed GitHub's additional `dir` attribute; the next narrow layout
exposed genuine title-wrap misalignment, corrected by shared heading rows.
Retain both failed receipts privately. No security gate was weakened.

The older opaque `gallery-speaking.gif`, every other existing media byte and
the prototype.3 release snapshot remain unchanged. No new release is published
by this README correction.

## Historical vr-26 GIF-first gallery

The prototype.3 README embeds **23 GIFs and one interface PNG**, all showing the
actual prototype at runtime source `f1aea4d24b2a0c40eef08ce1240ad6f1ecd3348e`.
`gallery-provenance.json` lists all 24 media hashes, 15 captured runtime-source
hashes, exact frame delays/dimensions and each sequence's meaning. Source hashes
identify working-tree bytes; normalized equality against the source commit
accounts explicitly for Windows CRLF/LF. No runtime source changed for capture.

| Files | Meaning |
|---|---|
| `gallery-hair-{claire,pixie,bob,angled,straight,curls,ponytail,twins,bun,double,braid}.gif` | Every actual selector option, 32 frames/3.20s each, manual yaw from front to both profiles; full bust, color/makeup, 80% zoom |
| `gallery-speaking.gif` | Hazel defaults saying synthetic "Hey, how are you?"; 33 timeline samples/2.75s |
| `gallery-view-{claire,facemesh,facedot,uniform}.gif` | Four presentations of the same paused speech pose; 24 manual-yaw frames/2.88s each |
| `gallery-pattern-{facedot,uniform}.gif` | Eight discrete density/gap states/4.40s each; not an exact sample count |
| `gallery-cursor-{eyes,head}.gif` | 24 sampled responses/2.88s each to synthetic pointer positions in the owned browser; system cursor unchanged |
| `gallery-jawline.gif` | Six discrete neck-depth states/3.30s |
| `gallery-zoom.gif` | Eight discrete browser zoom states/3.20s; native buttons share this control; high zoom can clip |
| `gallery-overlay-controls.gif` | Two actual Electron states/2.60s, collapsed/expanded tab; transparent pixels flattened to black, not desktop dragging/OS-blur footage |
| `gallery-overview.png` | Actual current browser interface with generated synthetic greeting |

Browser GIFs are 640x664 after proportional resampling; the native-control GIF
is 640x800. All repeat silently. Hair uses 10 sampled frames/second, speech
12, view/cursor sequences approximately 8.33; discrete-state animations use
longer holds. The onscreen 30/60fps label describes the **app**, not GIF timing.
These are not real-time performance recordings, listening/phonetic acceptance,
hair physics, photorealistic strands or approved likeness.

All 561 encoded frames across 23 GIFs were independently decoded with Windows
System.Drawing; frame counts, timings, dimensions and nonconstant pixels matched.
Decoded front/left/right samples of every hairstyle and representative samples
of every feature GIF were visually inspected. This is sample review, not a
claim that every frame was visually examined or the owner approved the result.
The existing local shared-palette quantizer uses 256 colors, no downloaded
encoder. The gallery's media total is approximately 39.7 MB: deliberately
GIF-heavy, with possible loading delay on slow connections.

Capture used the existing isolated Edge owner, disposable profile, separate
capability/RAM server, numeric cache and synthesis workspace, then stopped and
removed all owned processes/profiles. No active Verona runtime existed before
capture. Shared CPU/GPU/compositor resources were used sequentially, not driven
through another application. Native states reuse the final qualified
`hair-controls-native-06` captures of the same exact runtime; no native relaunch.
No device activation, supplied reference image, private speech, address bar,
capability, model asset or unrelated application's pixels are published.

The first capture clipped the bun at full-bust 100% zoom; it is retained privately
and excluded. Final all-style captures explicitly use 80% zoom. An attempted
inline layout override was blocked by the application's existing style CSP:
the public receipt records the effective built-in layout and measured PNG
dimensions, not the unfulfilled request. A raw-source equality guard initially
hit Windows CRLF/LF; normalized source equality and exact captured-byte hashes
are recorded separately. No capture gate or runtime security policy was weakened.
All older media and receipts below remain unchanged historical snapshots.

## Historical vr-15 color study

The prototype.2 README used `reference-*.png` and two `reference-*.gif` captures.
`reference-provenance.json` records 13 exact runtime-source hashes, all 9 media
hashes, browser/native receipts, actual pixel sizes and capture voice settings.
These show the real procedural 3D head, **not the supplied character sheet**.
The sheet is not redistributed. The result is a stylized appearance study,
not a photorealistic reconstruction or accepted likeness/expressions.

The neutral image is actual rest geometry; the turned image/turntable change
view orientation. Browser speech captures use synthetic "Hey, how are you?",
Zira/pitch request+8st/rate-2/bass+6dB/treble-3dB/emphasisnone. Native captures
use Hazel/default settings. The native overlay is actual composition over the
owned RGB(37,103,71) fixture; no other app is captured.

New GIFs have 40/24 frames, 640x493, 3.30s/1.92s. They use the existing local
shared-palette quantizer and were independently decoded; representative
speech/turn samples and all public PNGs were visually inspected. They are
silent 12-fps timeline/view samples, not 60fps recordings or listening acceptance.
The browser/native owners stopped and removed their disposable profiles.
Prior snapshots below remain unchanged, with their original provenance.

## Historical vr-12 presentation

These are actual Edge/WebGL2 captures of Verona's `vr-12` presentation, not
mockups or copies of the owner's reference images. The synthetic sentence is
"Hey, how are you?" using Microsoft Zira Desktop, pitch request +8 st, rate -2,
bass +6 dB and treble -3 dB. Emphasis is the unchanged application default
`none`; it was not visible in the owner's preferred-settings screenshot.
Application/reset defaults remain Hazel.

| File | Content |
|---|---|
| `overview.png` | Actual interface and generated speech state, 1280 x 1100 |
| `voice-controls.png` | Cropped actual voice controls, 350 x 590 |
| `turned.png` | Three-quarter cool polygon face and original layered waves, 843 x 650 |
| `skin-only.png` | Same generated skin with hair disabled and native edges enabled |
| `shaded.png` | Optional warm shaded view of the same revised geometry, 843 x 650 |
| `speaking.gif` | Forty sampled timeline frames, 640 x 493, 3.30 s |
| `turntable.gif` | Twenty-four original view-control samples, 640 x 493, 1.92 s |

GIFs are silent, repeating presentation previews: the 3.295-second generated
speech timeline is sampled at 12 fps and rounded to GIF centiseconds. They are
not 60-fps playback recordings, live inference demonstrations or independent
listening/phonetic acceptance. The turntable changes view yaw, not head motion
predicted from speech. See the [display measurements](../chapters/09-verona-character-and-waves.md).
These seven files and `provenance.json` preserve the vr-12 capture snapshot.
They are not recaptured desktop evidence; source hashes refer to that snapshot.
The first source prerelease's older appearance remains at its immutable tag.
The default restores the owner's referenced translucent-looking polygon
treatment; it is a shaded surface with blended contours, not an X-ray renderer.

Capture used the existing bounded test browser owner with a disposable profile,
independent RAM/capability/port, private numeric cache and private synthesis work.
No browser address bar, capability URL, private input, raw recording or model
file is published. Only this synthetic demonstration was exported.
The owned server/browser/profile were stopped/removed afterward.

Original PNGs were resized with Windows System.Drawing; an original shared
256-color median-cut palette avoids the default GIF encoder's noisy dithering.
Single-frame GIF data was assembled with per-frame local palettes, explicit
timing and infinite looping. Windows' independent decoder verified 40/24 frames;
first/middle/last decoded samples and actual PNGs were inspected. The first
default-dithered encoding was rejected; an encoder compilation/reference mismatch
was resolved using installed Windows .NET Framework, without package installation.

Local diagnostic receipts remain ignored under
`.local\qualification\polygon-media-01` and `polygon-correction-03`;
earlier captures are retained privately. The neighboring provenance file records
published file hashes and exact renderer source hashes, not private session data.
[Third-party terms](../../THIRD_PARTY.md) cover the underlying native geometry;
the supplied reference images and voice binaries are not distributed.

## Desktop captures

`desktop-controls.png` and `desktop-overlay.png` show the real native desktop
host. The latter is Windows composition over an owned solid green fixture,
not another application's contents or a simulated transparency checkerboard.
The synthetic greeting uses the Hazel default with unchanged default settings.
`desktop-provenance.json` separately records exact desktop source/image hashes.
These are screenshots, not a playback recording or independent listening test.

## Optional head and neck

`head-neck-overlay.png` shows vr-14's actual native shoulder-free framing over
the same owned green fixture, not a postprocessed cutout or another app.
The synthetic greeting uses Hazel and unchanged default voice settings.
`head-neck-provenance.json` identifies the exact captured runtime source,
native draw counts and final qualification. The original vr-12 and vr-13
captures/receipts above remain unchanged historical snapshots. Full bust is
still the default; this image demonstrates the separately selected option.
