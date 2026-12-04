# 07 - Editable Hazel, matching Claire and measured performance

**Current voice contract:** [vr-105 below](#kokoro-only-speech-and-exclusive-voice-ownership-vr-105)
supersedes vr-68's optional/mixed-provider policy. Older Windows-only and
Windows-plus-Kokoro descriptions and measurements remain historical.
**Current resource contract:** [vr-57 below](#selected-head-resource-ownership-vr-57)
audits the earlier five-head runtime; [vr-65/66 below](#native-model-selection-and-bounded-transfer-batches-vr-6566)
extend its ownership contract to six choices and four shared views. The vr-08 measurements that
follow remain historical, not current latency or memory promises.

**Idle warm sleep (vr-73):** [chapter11](11-autonomous-idle-life.md#let-a-silent-head-sleep-vr-73)
adds fixed 10% idle / 100% speaking opacity and event-driven suspension.
The measurements below are new, separate from the older startup/latency probes.

## An expression needs an author, not an automatic mood (vr-120)

The owner reports monotone client updates, then rejects cheekiness on an
ordinary technical update: the message and situation must justify the face.
The CLI defaults to `neutral`; text is not automatically classified.
The vr-116 guidance encourages a fitting explicit expression, not a quota,
randomness or a performance demonstration. Changing a skill cannot make an
already-open chat load it or establish what that chat requested previously.

The actual path preserves the caller's choice:

```mermaid
flowchart TD
    A["agent.main: expression / intensity / gain"] --> B["Manager shared-say"]
    B --> C["SharedHead.submit: snapshot this FIFO utterance"]
    C --> D["SharedHead._play: native say payload"]
    D --> E["AgentBridge.command: validate and send"]
    E --> F["app.js native prepare: controls to /api/generate"]
    F --> G["FaceEngine.generate: explicit neural conditioning"]
    G --> H["FaceRenderer.setClip / draw: audio-clocked geometry"]
```

`engine.expression_condition` preserves the learned base conditioning and
sets the chosen explicit channel. Non-neutral generation compares the same
audio under neutral conditioning and amplifies only the difference; native
adapters fit both geometries before amplification. `Handler.do_POST` includes
expression, strength and gain in the complete-clip key, while its speech key
does not: changing the face can reuse identical synthesized audio, not the
wrong expression's motion. Kokoro does not implement emotional prosody.

`FaceRenderer.setClip` also enables the optional sideways lip cue only for
cheekiness metadata. Its checkbox can remove/restore that cue without neural
regeneration. `clearClip` removes both motion and cue; a label alone does not
keep a facial expression active after Stop. Other expressions rely on actual
conditioned geometry, not that extra cue.

`tests.run_expression_smoke` takes an explicitly exported public-safe WAV,
never a conversation recording, and generates complete neutral, happy and
cheekiness clips with identical PCM, strength0.35 and gain4. The December4
fixture has134frames per clip and distinct motion hashes. Maximum quantized
neutral-relative displacement is1.1653cm for happy and0.4756cm for cheekiness.
At the same1.2second speech time, muted software-WebGL FaceMesh captures differ
by123,179and129,329pixels respectively; toggling the cheekiness cue changes
22,759pixels and restores exactly. Clip removal restores the rest face.
The new CLI/FIFO regressions preserve explicit settings and per-job snapshots;
the complete Python suite passes243cases.

These are technical differences, not proof that a person recognizes or likes
an emotion, hears expressive speech, or accepts phonetic accuracy. There is
no observed expression-dropping bug in this traced path and no new emotion
inference policy. The first browser fixture fetch was canceled with
`net::ERR_ABORTED` and no handler error; retain its receipt. Eager exact-length
fixture loading passes end to end, without proving that earlier abort's cause.

## Kokoro-only speech and exclusive voice ownership (vr-105)

The owner selected Kokoro after listening to the voices, asked to archive
Microsoft speech for possible later reuse, and required different physical
heads to use different voices. `local_voices.voice_metadata` preserves the
upstream15female/13male labels across28English styles. Those labels do not
select a face model or establish human identity or perceptual uniqueness.

`speech.installed_voices` is metadata-only and advertises only the installed
Kokoro pack. Missing setup fails, without Windows enumeration, provider
fallback or runtime downloads. `agent_speech.SpeechWorker` owns one Python
worker, not a Windows parent plus a second Kokoro worker. Its metadata
handshake loads no neural stack; `LocalSynthesizer.synthesize` verifies pinned
assets and lazily loads the same CPU model used across styles. PCM validation,
EQ, silence padding and the audio-clocked face remain unchanged. EOF is sent
before bounded teardown so Windows interpreter wrappers can exit gracefully.
Pitch/emphasis stay reset/disabled; speed/EQ remain supported.

Inventory-then-create alone cannot enforce exclusivity across independent
processes or live changes. `voice_ownership.VoiceOwner.reserve` therefore
holds a nonblocking OS byte lock per exact Kokoro style ID, using the existing
manager-recovery lock pattern. The process owns the handle, not a guessed PID
or deletable metadata claim. New automatic allocation tries unused styles;
explicit occupied choices fail. Lock files remain after release and are never
deleted to recover a voice. Startup reserves before expensive face loading.
An incompatible live head or uncertain old descriptor owner blocks adoption;
only confirmed exited owners with pre-request connection failure are excluded
and reported without deleting descriptors or restarting anything.

`Handler.do_POST` reserves even before a complete-cache hit, including an
explicit override. Selected voice, one replayable clip, one preview and at
most one in-flight style are reference slots over the same bounded handles.
Failures discard the pending slot; replacing/clearing audio releases only
unreferenced styles. A voice still belonging to a replayable result cannot be
given to another head. Shared clients are not heads: they intentionally use
their physical head's selection and existing FIFO.

`app.selectVoice` stops/discards old playable audio before the protected
selection request. Occupied choices preserve the selected voice; a lost
response triggers read-only inspection, never another selection. If inspection
fails, speech is blocked until explicit inspection/reload. Both native
configuration and menu acknowledgement await the asynchronous control result
through `session-controls.apply` and `agent-player.startAgent`, rather than
mistaking a changed dropdown for a successful reservation. A confirmed change
clears server replay caches and releases the previous unreferenced style.
Native job admission/cancellation/uncertainty remain independently scoped.

Normal close releases handles after owned audio/server teardown; process exit
also releases OS locks. This protects cooperating updated heads sharing this
Windows account's registry, not arbitrary code, old uncooperative runtimes,
other accounts or exported recordings. Already-running imported modules do
not update themselves. Archived source snapshots live under
`archive/windows-speech`, requiring a new explicit restoration decision and
qualification; no runtime switch activates them. Historical voice reports,
frozen books and release tags are unchanged.

## Generation time is not speaking time (vr-117)

The previous45second diagnostic measured how long the Kokoro worker spent
preparing audio. It was never the duration of that audio, although separate
25second PCM, motion and browser checks also existed. The owner explicitly
removed every spoken-duration cutoff and selected90seconds as the threshold
for suspiciously slow Kokoro generation.

`agent_speech.SpeechWorker._call` now uses one90second deadline for the complete
generation response, not90seconds per transport chunk. `local_voice_worker.main`
emits at most49,152raw PCM bytes per JSON message and a final completion marker;
the one-message parent queue supplies backpressure. Concatenation reconstructs
the complete RAM-only audio. A malformed partial response poisons/closes the
worker rather than letting a later request consume stale audio. No retry,
saved audio, fallback voice or hidden utterance splitting is introduced.

`speech.finish_speech`, `engine.FaceEngine.generate` and
`agent-player.startAgent` no longer reject long audio. Playback finishes on the
actual audio `ended` event or an explicit failure/cancellation, not a fixed35second
timer. `SharedHead._play` no longer expires active speech; CLI `say`/`shared-say`
have no default total deadline. Optional finite `--timeout` remains an explicit
caller cancellation budget. Metadata loading, individual RPCs, queue readiness
(180seconds), queue capacity and cancellation confirmation (100seconds) retain
their separate safeguards. The280character input bound is unchanged.

This removes a policy cutoff, not physical memory/compute limits. PCM, motion
frame count, model preparation and GPU storage grow with clip length; a real
resource/device error remains explicit. Qualification covers32second PCM
transport/padding,26second complete mocked motion, and125second synthetic
playback advanced beyond1,000seconds of simulated time without cancellation.
It does not establish unlimited-length real-world performance.

An isolated CPU timing probe on December4 used an otherwise unused, exclusively
locked Kokoro Bella style, fixed public-safe lines and no playback or motion:
cold synthesis9.530seconds for2.436seconds of padded audio; warm synthesis
3.077seconds for2.287seconds. Audio remained in RAM and the probe released its
voice/worker. This did not reproduce Arlo's earlier45second failure, does not
identify that failure's cause, and is not an Arlo latency or listening guarantee.

## Measured idle performance mode (vr-73)

These are historical vr-73 measurements. vr-74 keeps the same sleep/render
mechanism but makes it immutable and opt-in at head creation; normal heads
never acquire a performance toggle. The updated native fixture tests both
creation policies, not the old within-head benchmark transitions. Reproducing
the exact eight-window protocol requires the vr-73 source snapshot `c6ae6d9`.

The final local `idle-performance-final-01` qualification compares the same
warm Claire Surface/makeup head, original waves, head/neck framing and 120%
zoom, with blinking, idle life and head-follow choices retained. Eight
16-second windows use off/on/on/off ordering for each of two cursor workloads.
One second settles each transition. The cursor fixture changes only the
isolated Electron process's cursor-read function; it never moves the owner's
cursor or drives their live head. The native window is unfocused/invisible,
so these are renderer/process measurements, not OS-composition benchmarks.

`tests/performance_smoke.cjs:metrics` takes actual cumulative CPU seconds from
all five stable owned Electron processes and divides deltas by measured wall
time. **100% here means one CPU core**, not Task Manager's whole-machine scale.
Each table cell aggregates two windows, about 32 seconds per condition.

| Cursor workload | Mode off, one-core CPU | Mode on, one-core CPU | Draws off / on | Cursor polls off / on |
|---|---:|---:|---:|---:|
| Stationary | 2.786% | 0.305% | 145 / 0 | 751 / 0 |
| Continuously moving synthetic cursor | 28.856% | 0.368% | 1,930 / 0 | 806 / 0 |

This run removes about **89.1%** of the measured stationary Electron CPU and
**98.7%** under moving-cursor tracking. The stationary result depends on which
occasional gestures/blinks happen in short windows; it is not a universal
reduction. Sleep has zero measured automatic draws and cursor samples in both
workloads, rather than a promise that every remaining process uses zero CPU.
The required parent watch, audio/control bridge and server stay responsive.

Memory does **not** show substantial steady-state savings. Under moving
cursor, aggregate Electron working set averages **755.68 MiB off / 754.61 MiB
on**, and private bytes **400.02 / 399.06 MiB**. Stationary windows average
768.96 / 751.91 MiB working set, but the normal-mode endpoint also falls as
startup/transient memory settles; that difference cannot be attributed
confidently to this feature. These sums exclude the separate Python inference
host, manager and speech worker, and shared working-set pages may be counted
in more than one process. The model, selected GPU buffers and latest speech
remain warm. This is a demonstrated idle-work reduction, **not model unloading,
a whole-head RAM total, a GPU-energy measure or a machine-wide speedup**.

Final native checks cover **six actual heads x four views**, including MPFB and
Mark. No sleeping redraws, uploads, storage calls or cursor polls occur in
the bounded samples. A native composited-alpha comparison checks 61,103 opaque
source pixels: idle alpha is one tenth within two 8-bit levels, while menus
stay opaque. Every head plays/ends a decoded synthetic WAV; Claire also uses
actual local face and voice jobs, advancing audio time, cancellation and mode
changes during speech. Preparation stays dim; playback becomes opaque.
The additional controls preserve their normal value and other saved choices.

`tests/run_performance_smoke.py` reuses the existing isolated-engine/native
fixture with separate profiles, derived cache and speech root. `--model all`
includes measurements; `--checks-only` skips those eight long windows.
Unit/media/controller, nine HTTP and nine existing book checks pass. Initial
harness attempts remain: screen API called before native readiness, an invalid
two-control transaction and a fixed startup-delay assumption were corrected.
A missing authored reference input stopped the first remaining-model run
after Claire passed; the exact pinned local input was supplied, not fetched.
No application failure was hidden or accuracy gate weakened. Muted native
playback and owned snapshots are not human listening or owner acceptance.

Presentation note: [chapter 08](08-facial-definition-and-fluidity.md) supersedes
this slice's voxel topology and payload measurements with native contour loops,
shading and static cosmetic eyes. This chapter preserves the vr-08 baseline.

Workstream `vr-08`, November 18, 2026. This extends the same local prototype,
not a second application. [Chapter 06](06-text-to-face-prototype.md) preserves
the original Mark baseline. Human listening, expression quality and anatomical
lip-contact acceptance remain open; numerical and muted browser checks do not
establish them.

## What changed, and what did not

The owner requested better performance, Hazel by default with editable voice
characteristics, and a female mesh head with optional hair. Reusing the Mark
coefficients on a reshaped feminine silhouette would break the identity/basis
contract. The current app therefore uses the official matching Claire model,
PCA basis and native topology. This is a genuine identity change, but its larger
network costs more CPU per new line than Mark.

Speech still comes from installed Windows desktop voices. No additional TTS
model, Python dependency, npm package, device capture, cloud endpoint or service
installation was added. Old Mark assets are retained locally for the historical
probe; fresh Claire setup needs only about 337 MB of pinned model/sample data.
The default launcher remains `Verona.cmd`.

## Voice settings are data, not executable markup

[`VoiceSettings`](../../verona/speech.py) validates a small immutable contract:

| Setting | Range | Mechanism |
|---|---|---|
| Pitch | integer -8 to +8 st request | System.Speech prosody |
| Speed | integer -5 to +5 | native `SpeechSynthesizer.Rate` |
| Emphasis | none/reduced/moderate/strong | System.Speech emphasis |
| Warmth/bass | integer -6 to +6 dB | local smooth low-frequency shelf |
| Brightness/treble | integer -6 to +6 dB | local smooth high-frequency shelf |
| Playback volume | 0 to 1 | browser audio gain; no regeneration |

Booleans are not accepted as integers. Unknown fields, nonfinite values,
unsupported emphasis and out-of-range values fail before synthesis. Hazel is
selected by exact installed name; if absent, the UI/CLI explicitly names the
available fallback instead of pretending Hazel exists. Other installed English
voices remain selectable. Reset restores the default voice and neutral settings.

`speech_markup` constructs XML with ElementTree. User text is an escaped XML
text node inside application-owned `speak/prosody/emphasis` elements, never
parsed as tags. A supplied `<audio>` string remains literal text, not a remote
resource. Invalid XML characters are rejected. The fixed PowerShell program
receives generated SSML, native rate, voice and a private temporary path through
JSON stdin. User text still never enters executable PowerShell. No arbitrary
SSML, remote audio, file path or speech-engine installation endpoint exists.

The pitch label deliberately says **request**. Actual engine behavior depends
on the installed voice and is not an acoustically calibrated semitone shifter.
For the permitted synthetic sentence "We see a blue moon.", Hazel produced
these measured results:

| Change from defaults | Padded duration | Estimated median voiced frequency |
|---|---:|---:|
| None | 2.765 s | 186 Hz |
| Pitch +6 request | 2.765 s | 222 Hz |
| Pitch -6 request | 2.765 s | 157 Hz |
| Speed +2 | 2.341 s | 186 Hz |
| Speed -2 | 3.295 s | 186 Hz |
| Strong emphasis | 3.962 s | 208 Hz |

Frequency estimates use bounded autocorrelation windows, not a perceptual
evaluation or proof of exact pitch calibration. Emphasis also changes duration;
it is not the independent neural expression control.

### Tone shaping preserves the waveform's timeline

`shape_tone` operates on the synthesized PCM before the existing leading/
trailing silence. It pads each end with 0.5 seconds of zeros to reduce FFT
wraparound, applies real frequency-domain shelves, inverts the transform and
crops to the original sample count:

```text
low(f)  = 1 / (1 + (f / 300)^4)
high(f) = 1 - 1 / (1 + (f / 2200)^4)
gain(f) = 10 ^ ((bass * low(f) + treble * high(f)) / 20)
```

EQ does not stretch speech or change the audio-clock origin. If its result
exceeds 0.98 peak magnitude, the complete waveform is uniformly reduced before
16-bit conversion, rather than hard-clipped. Zero EQ returns the original PCM.
The final shaped waveform drives **both** neural motion and playback.

`Preview voice` uses the same validated synthesis path without neural inference.
Its native audio control requires an explicit Play action. The prior face clip
is not replaced by a voice-only preview. Preview/face playback pause each other;
editing draft settings invalidates a prepared preview. Generated clip details
retain their actual settings even when the draft controls are later reset.
Generate applies edits to a new complete audio/motion timeline.

## Claire is a matching native model, not a cosmetic retarget

[`fetch_claire_model.py`](../../scripts/fetch_claire_model.py) pins
[`nvidia/Audio2Face-3D-v2.3.1-Claire`](https://huggingface.co/nvidia/Audio2Face-3D-v2.3.1-Claire/tree/a46eafb067adfdd7cc8f5c7941586b309004561c)
at `a46eafb067adfdd7cc8f5c7941586b309004561c`, with exact sizes/SHA-256 for
the network, PCA data and implicit-emotion database. The matching
`claire_geom_v2_topo1.ma` comes from Maya-ACE revision
`f0dc13670952c495450dab1655c94e9056c9d7d9`, whose
[compatibility guide](https://github.com/NVIDIA/Maya-ACE/blob/f0dc13670952c495450dab1655c94e9056c9d7d9/sample_project/README.md)
pairs this topology with v2.3.x-Claire. Model and sample licenses remain
separate; see [third-party notices](../../THIRD_PARTY.md).

The scene is parsed only as numerical native geometry; Maya/MEL is never run.
Claire retains 61,520 original skin vertices, 123,036 edges and 123,036
triangulated faces. Its skin basis has **140 coefficients**, with **169 total**
network predictions; Mark's 272/301 layout is not reused. Conditioning uses
Claire's `cp1_neutral` shot, frame 212 within that shot, and input strength 1.0.
Implicit16/explicit10 emotion channels and rational 16-kHz/30-fps timing remain.

Native rest positions and PCA mean are not identical: median per-index distance
is 0.04936 cm, maximum 0.97871 cm. The matched identity, dimensions and bounds
are checked; no exact-rest-coordinate claim is made. Motion uses Claire's own
mean/basis, not the sample rest positions.

`reduced_mesh` keeps native-edge-connected clustering, so touching disconnected
lip surfaces are not sewn together. Claire's lip sampling region uses its own
coordinates (`abs(x)<4.5`, `138.7<y<141.8`, `z>2.5` cm), not Mark's y-range.
The initial wider region unnecessarily densified the chin; actual screenshots
guided the narrower lip region. Fine/global cells remain 0.15/0.85 cm. The
current skin contains 6,545 samples, 16,073 edges and 13,078 triangles.
This is not a claim that reduced topology preserves every contact detail.

[`appearance.py::claire_hair`](../../verona/appearance.py) creates an original
2,240-point bob with 2,160 strand edges and 4,320 depth triangles. A smooth
front-opening transition keeps the central face/eyes clear while side/back
strands extend lower. Early screenshots exposed scalp intersections and then
overlong front curtains; the shell/opening were corrected, not accepted from
geometry counts alone. Hair is cosmetic/static and independently toggleable,
not a learned deformation, physics simulation or extra downloaded asset.

Hair buffers append to the aligned mesh payload, with their own position/edge/
triangle offsets. The same quantized shader draws them with depth testing.
No per-frame hair positions are transmitted. Current mesh bytes including hair:
407,352; neutral edge offset 39,272; triangle offset 167,856. Each skin frame
contains 39,270 bytes. An 83-frame greeting needs 3,259,410 motion bytes, about
37% less than the original Mark clip, without lowering the neural frame rate.

## Performance: eliminate repeated work, then measure the remaining cost

[`FaceEngine`](../../verona/engine.py) still verifies **all original pinned
assets on every startup**. `claire_topology` caches only derived selected
indices/connectivity/rest-distance evidence under ignored `.local/cache`.
The filename fingerprints asset identities and the reduction algorithm version.
An atomic numeric NPZ uses `allow_pickle=False`; dimensions, dtypes, index bounds,
uniqueness and finite rest bounds are validated on load. A malformed cache fails
explicitly and names the exact file to remove/rebuild; it is not silently ignored.
Neither user text nor speech enters this persistent cache.

Inference and PCA reconstruction use bounded batches of four. Final partial
batches retain all original frames, and cancellation is checked between batches.
Two ORT intra-op threads, one inter-op thread and the existing two-thread BLAS
bound remain; these are per-pool bounds, not a zero-contention promise.
Measured eight-frame Claire batching differed from serial coefficients by at
most `3.815e-6`. Representative alternating trials measured 0.205 s batch-four
versus 0.231 s serial; other runs varied substantially on the shared machine.
Disabling ORT spinning and using one inference thread were slower in the bounded
comparison, so neither change was adopted.

[`State` and `Handler.do_POST`](../../verona/server.py) keep only one latest
successful clip and one latest synthesized speech object:

1. Identical normalized text/voice/settings/expression/strength reuses that
   complete clip, including its identifier, audio and motion.
2. Expression-only changes reuse the matching speech but rerun neural motion.
3. Voice/text/settings changes replace the one speech entry; there is no
   multi-entry history, disk speech cache or automatic export.

Canonical speech-key hashes remain in RAM, not logs. Failed work does not
masquerade as a newly successful clip. The existing single nonqueued generation
slot also protects previews/cache transitions; exact Host/Origin/capability
checks apply to both POST routes. Old four-field requests remain supported;
`voiceSettings` is the only optional added field.

Observed permitted greeting measurements, not latency guarantees:

| Operation | Measured result |
|---|---:|
| Original Mark uncached startup | 3.586 s |
| Initial Claire uncached startup | 3.400 s |
| Claire derived-cache startup, latest three runs | 1.360 / 1.530 / 1.449 s |
| Original Mark new greeting motion | 1.903 s |
| Claire new greeting motion, browser run 03 | 3.596 s |
| Claire new greeting client ready, run 03 | 4.617 s |
| Exact latest repeat client ready, run 03 | 0.036 s |
| Exact repeat server work, run 03 | 0.00019 s |
| Final hair candidate, new greeting client ready, run 04 | 6.807 s |
| Final hair candidate, exact repeat client ready, run 04 | 0.059 s |
| Final candidate new greeting motion, run 04 | 5.580 s |

The tradeoff is explicit: warm startup, repeat work and motion payloads improve;
**new-line inference is slower than the original Mark model**. The UI now
reports actual client-ready time plus server time, not just inference duration.
30-fps neural articulation and audio-clocked interpolation were not reduced to
manufacture a speed claim.

## Verification, failure corrections and operation

Thirty-one focused checks cover escaped SSML/settings, tone length/headroom/spectral
change, Hazel default, derived-cache reuse/corruption, batch-tail reconstruction,
cancellation and bounded HTTP cache/preview transitions. Real installed voices
and waveform effects were also exercised; fixtures alone are not that evidence.

Sixteen passing isolated Edge scenarios in `claire-browser-04` extend all previous transport/error checks with
Hazel selection, hair visibility/turn/toggle, identical repeats, expression-only
speech reuse, preview/edit/reset and generated-settings provenance. The native
audio control exposed embedded `data:image` icons in CDP; the first final network
assertion incorrectly called them external requests. The harness now records
embedded browser images separately and still rejects real nonlocal requests.
Failed receipts remain; they are not counted as passes. Playback is muted,
screenshots are visually inspected, and the owned server/browser/profile are
cleaned up after qualification.

```powershell
.\.local\cpu-env\Scripts\python.exe -m unittest discover -s tests -q
.\.local\cpu-env\Scripts\python.exe -m tests.run_browser_smoke --output .local\qualification\new-claire-run
.\.local\cpu-env\Scripts\python.exe -m verona.generate --text "Hey, how are you?" --pitch 3 --rate 1 --bass 2 --emphasis moderate --output .local\new-claire-export
```

Use new qualification/export directories; prior evidence is preserved.
Fresh setup uses `-m scripts.fetch_claire_model`; runtime downloads nothing.
CLI export deliberately saves audio/motion/mesh/metadata. Browser operation has
no application transcript history or localStorage; temporary synthesis WAVs are
removed. Reload clears the page, stopping Python clears both RAM caches, and
the model-derived geometry cache survives restart. Ctrl+C ownership, loopback
capability boundaries and omitted SDK/contact/teeth/tongue/eye-joint processing
remain as described in chapter 06. No listening or phonetic accuracy acceptance,
book rendering, release, installer or deployment is implied.

## Real chat use: separate head cost from a busy machine (vr-61)

The owner's opted-in chat uses one existing original Claire head, Hazel,
reference color/makeup, original hair and whole-head cursor following. The
first bounded observation leaves that loaded vr-57-era window unchanged:
one-second samples cover twelve idle seconds, one useful animated summary and
eight post-speech seconds. All eight owned process IDs remain the same.
No development capture runs during this window. This is interactive use, not
an isolated off/on benchmark; cursor movement and other applications remain
uncontrolled. The shared manager is outside the measured head tree.

On this 16-logical-processor machine, the tree averages **0.065% of machine
CPU** during the 12.008s idle window and **887.04MiB private committed memory**.
Generation-labelled intervals average 11.73% CPU; playing-labelled intervals
average 2.674%. The uncached animated reply starts at **21.412s** and completes
at **30.220s**, including playback. Both latest-only caches miss. One-second
state labels are observations near transitions, not exact phase attribution.

Private commit peaks at 963.82MiB and averages 940.72MiB over the eight-second
post-speech window. That is not unique physical RAM, GPU memory, a proved leak
or a fully settled steady-state result. Whole-machine CPU is already 42.17%
in the idle lane and 52.31% during generation: attributing that entire load to
Verona would be wrong. The private receipt is
`.local/qualification/live-use-01/receipt.json`; it contains metrics/settings,
not captured conversations, audio or descriptors.

Two **planned**, independently tracked follow-ups result:
[vr-62](../../TODO/62_ANIMATED_REPLY_LATENCY.todo) attributes synthesis,
inference, packing/delivery and player preparation before choosing latency
fixes; [vr-63](../../TODO/63_LIVE_HEAD_MEMORY.todo) attributes the complete
host/voice/Chromium/GPU-helper memory cost before diagnosing avoidable retention.
Neither is an implemented improvement or authority to lower the requested
visual quality, silently switch to voice-only, add a permanent profiler or
retain an unbounded speech cache. Further observations belong at real use
checkpoints, labelled separately from development-test contention.

A separate qualification finding becomes planned
[vr-64](../../TODO/64_NATIVE_SHUTDOWN_DIAGNOSTICS.todo): intermittent native
close delays can postpone resource release. A native MPFB 20-second close gate
failed once and passed unchanged in a separate run; an earlier pre-blink
qualification also retained a close timeout. No causal attribution, larger
timeout or claim of a fixed shutdown bug follows from that passing retry.

## Selected-head resource ownership (vr-57)

November 21, 2026. The owner's question was whether using FaceMesh secretly
loads every available character. It does not. A presentation is not a trained
speech identity: FaceMesh, FaceDot, UniformPolygons and Claire share Claire's
native-index motion. Removing that network/PCA while retaining its animated
lips would remove the speech-motion system, not merely an unused model.

### Following the actual owners

| Boundary | What is actually resident or active |
|---|---|
| `SessionManager` | Catalog strings, owned processes and bounded descriptor/status data; no `FaceEngine`, NumPy or ONNX Runtime import in a fresh manager. |
| `agent_host.host` / `FaceEngine` | One matching Claire network, selected 140-component PCA, conditioning, native display geometry and one local voice worker per explicitly created warm head. |
| `variants.prepare_variant` | Only the chosen adapter. Plain Claire reads no MPFB/reference asset. Reference choices read their fitting reference; MPFB additionally binds native target geometry/controls. Male-SharpJawline maps complete poses. |
| `State` / `Handler.do_POST` | One successful clip and one synthesized sample in RAM; exact-repeat and expression-only reuse remain bounded. One nonqueued generation slot per head. |
| `FaceRenderer` | Shared source/rest geometry plus the selected view's GPU indices; hidden hair has no GPU buffers. No cache of all view/style meshes. |
| MPFB player | Managed heads create only their visible wire renderer; the standalone comparison intentionally has wire and shaded canvases. Wire rendering now allocates/uploads no unused normal buffer. |
| Electron / lifecycle | One isolated compositor/profile per head, event/audio-driven drawing, conditional cursor polling, parent watches and explicit owned cleanup. A different port alone is not isolation. |

`scripts.probe_cpu` imports Mark manifest constants for its separate research
entrypoint, but Claire passes its own pinned `network.onnx` explicitly.
Importing constants does not open Mark weights. The live numerical probe
records exactly one inference-session creation and no optional adapters.
There is deliberately no shared mutable multi-head speech service or model
pool: multiple warm heads still multiply neural, speech and Chromium costs.

### Why the changes help

The manager previously reached `engine` through its reused HTTP server and
loaded numerical/inference DLLs without constructing a face. `server.py` now
keeps its engine annotation type-only and imports generation helpers only in
the face request path. `speech.shape_tone` imports NumPy only when nonzero
shelves need it. Creating a real head still performs the same asset checks and
warms the same engine; failures are not deferred into fake readiness.

`FaceEngine.__init__` needs the full 61,520-vertex PCA temporarily to select its
15,375 display vertices. Its local `basis` reference previously survived until
the constructor returned, overlapping ONNX session construction. Explicitly
releasing that temporary after the contiguous selected copy lowers the startup
peak; it does **not** make the steady-state speech model 100 MiB smaller.
The regression checks source-array lifetime at inference-session creation.

`FaceRenderer.setPresentation`, `setFraming` and `setHairVisible` now release
inactive front/crop/full index buffers, unused optical edge buffers and hidden
hair buffers. Original hairstyle data remains recoverable from the one source
payload, but an unused original GPU hairstyle is not retained beside curls.
Controls, fits and the current clip survive switching; geometry is rebuilt on
selection rather than cached forever. Shader programs, source rest data and
the roughly 1 MB base payload remain shared necessities, not additional models.

Unlit views also retain motion only in the GPU, not a second JavaScript array.
Selecting lit Claire reads that **same current GPU buffer** back once for
animated normals, checks WebGL errors and keeps only two normal slots.
Returning to an unlit view drops the CPU array and those slots. At the maximum
750 frames this removes a retained 69,187,500-byte JavaScript motion reference;
garbage collection is not an immediate RSS reduction guarantee. The explicit
switch back to lit rendering can incur a readback stall. No network request,
speech regeneration, changed sample, lower frame rate or quantization is used.
`clearClip` frees motion and normal buffers; context loss still stops playback
and requires explicit reload. Failed readback is an error, never zero-motion
success. New owned profiles/processes were used; existing owner windows were
not restarted, refreshed or used as test clients.

### Measurements, not universal promises

Two fresh-process samples per side, pinned Python 3.13/CPU assets, two BLAS/OMP
threads, disposable cold derived caches and synthetic 0.4-second PCM:

| Measurement | Before | After |
|---|---:|---:|
| Empty manager private committed memory | 68.69-70.04 MiB | 18.82-18.95 MiB |
| Head startup peak working set | 386.78-387.74 MiB | 288.11-288.46 MiB |
| Head ready working set | 264.28-268.45 MiB | 268.23-271.97 MiB |
| Actual Claire FaceMesh geometry buffers, hair off, after repeated view/hair cycles | 3,055,342 bytes / 23 buffers | 754,894 bytes / 9 buffers |

The last row is a **75.3% reduction in instrumented geometry-buffer allocation**,
not total VRAM, Chromium memory or total system use. Other hair-off views in
the same actual-mesh sweep use 883,666-945,150 buffer bytes. Three identical
sweeps and further hairstyle/crop changes return to the same allocation.
Unlit motion has zero CPU normal slots; lit motion has two, released on return.
The GPU-to-CPU recovered samples match every original quantized element.
No continuing idle draw loop was observed in the bounded fixture interval.

Mesh and neutral/happy motion SHA-256 values match before/after exactly.
Synthetic generation latency varied across runs; no inference-speed or
steady-state head-memory improvement is claimed. These are isolated CPU-engine
measurements, not complete Electron-tree or eight-head capacity measurements.
Long speech still needs a current server clip and GPU motion; non-neutral
expressions still require two inference passes. MPFB binding/native fitting
still adds work. Shorter text, warm reuse and closing unused owned heads remain
the safest operational performance choices.

### Qualification and retained failures

The 82-case CPU suite covers imports, PCA lifetime, generation, cache/error/
cancellation and ownership. Real-asset software-WebGL comparisons retain
byte-identical original pixels in all four Claire views and both native
comparison canvases. They exercise selected-only geometry, repeated
view/hair/crop changes, lazy motion readback, clip cleanup and unchanged
color-only work. The native session lane exercises all five actual variants,
simultaneous independent heads, speech cancellation, CLI control, external
ownership and manager-parent death. Actual hardware-backed browser color/
playback checks and isolated Electron manager/pin/layout fixtures are separate
from software rasterizer comparisons; muted audio is not listening acceptance.

The old full browser harness did **not** pass unmodified in this environment:
its exact crop-restoration gate found 2-5 differing channel bytes, and the same
gate also failed against untouched `4c5a8dd` renderer source. A software retry
passed crop restoration but failed a rasterizer-sensitive iris-spoke count.
Those receipts are retained, not relabelled as passes or fixed by loosening
pixel thresholds. Independent baseline pixel comparison and native/live
playback lanes cover the changed mechanisms. A later native run also timed
out waiting for a structural-reference head to disappear; its owned cleanup
completed. The unchanged close threshold passed all five variants in
`performance-sessions-03`, including the subsequent CLI, external-survival
and parent-death checks. That intermittent timeout's cause is unproven;
the later pass does not erase it or establish universal shutdown reliability.

The older hairstyle test counted newly created buffer identities left alive;
replacing the original buffers correctly changes their identities. It now
checks balanced create/delete ownership and bounded peak additional buffers,
while the newer instrumentation checks exact retained byte counts per view.

Private receipts: `.local\qualification\performance-baseline-01`,
`performance-candidate-01`, `performance-final-01`, `performance-realmesh-01`,
`performance-browser-colors-02`, `performance-electron-01` and the numbered
`performance-sessions-*` runs. Failed full-browser/software/native runs remain
beside them. None is a human expression review, independent audio audition,
universal frame-rate claim, new release or permission to interrupt live heads.

Reproduce the bounded process probe and then compare its static real mesh:

```powershell
.\.local\cpu-env\Scripts\python.exe -m tests.run_performance_probe --output .local\qualification\new-resource-probe
node tests\test_appearance_rendering.mjs --baseline=4c5a8dd --real-mesh=.local\qualification\new-resource-probe\1-engine
```

The process probe writes static model-derived geometry, never speech audio or
transcripts. It cannot establish multi-head capacity or perceptual accuracy.

## Native model selection and bounded transfer batches (vr-65/66)

The lightweight catalog in `verona/session_config.py:MODELS` now separates six
selectable shapes from **two neural identities**. `agent_host.host` chooses
`FaceEngine("mark")` before loading any weights for Mark. Other heads require
Claire; native MPFB additionally loads only its selected transfer/faceunit data.
Catalog strings and imported asset manifests are not resident model weights.
The manager still imports neither NumPy nor ONNX Runtime.

`FaceEngine.__init__` keeps each network paired with its actual assets:

| Neural identity | Skin PCA / network outputs | Implicit conditioning | Audio input strength |
|---|---|---|---|
| Claire v2.3.1 | 140 / 169 | `cp1_neutral`, frame 212 | 1.0 |
| Mark v2.3 | 272 / 301 | `g2a_neutral`, frame 33 | 1.3 |

Both use the CPU provider, four-frame inference batches and their matching
native control topology. Mark does not pass through `verona_rest_shape`.
Its pinned scene supplies numerical skin connectivity and eye bounds; no Maya
scene is executed. As before, the full source PCA array is released after the
selected contiguous copy and before creating the inference session.

`mesh_payload` packs one selected skin, optional procedural hair and cosmetic
eyes into the existing Int16/Uint32 contract. Native Mark and MPFB are uniformly
aligned to the shared eye frame:

```
render position = (native position - native eye midpoint) * eye-span scale
                  + shared eye midpoint
native position = (render position - shared eye midpoint) / eye-span scale
                  + native eye midpoint
```

This similarity preserves shape and relative displacement; it does not warp a
native identity into Claire. The factor/origin/offset are exposed in
`mesh_metadata.renderTransform`. Display-space distances and neck settings are
in the shared rendering scale, not a physical head-size measurement. Packing
adds at most half a quantization step per coordinate.

### Exaggeration after, rather than before, a constrained fit

The historical MPFB path amplified Claire first and projected the result into
native faceunits bounded to 0..1. Saturation could discard the requested gain.
The shared path in `apply_transfer(..., shared=True)` instead maps each small
conditioned batch and its same-audio neutral batch separately. Each projection
retains the bounded 160-step native fit; the final geometry is:

```
native output = fitted neutral + gain * (fitted expression - fitted neutral)
```

Gain remains 2 or 4. **Final exaggerated geometry is no longer constrained to
the native 0..1 rig envelope.** This is a deliberate expressive tradeoff, not
an anatomical/contact guarantee or recovered unsupported motion detail. It
adds a second native fit, not a third neural inference pass. Neutral or
zero-strength clips still need only one prediction/fit per batch.

`FaceEngine.generate` maps at most four source frames at once, packs the native
result directly and checks cancellation before inference, between predictions,
inside native fitting and before packing. It no longer needs the shared MPFB
player's old complete Claire clip plus complete Float32 native trajectories.
Only one successful clip remains in RAM. The legacy report path retains its
original Float32/bounded behavior so old studies do not silently change meaning.
Errors, invalid model selection and out-of-range packing fail explicitly.

The exact-source unit checks cover post-fit rather than pre-fit exaggeration,
unchanged inference-pass count, actual Mark-only asset selection and release
of its full source PCA before ONNX startup. Actual-model/environment results
remain separate from these fixtures and from human accuracy acceptance.

### Actual selected-model resource samples

Two fresh isolated engine processes per choice used twelve synthetic silent
frames, a cold derived-topology cache and the same bounded thread settings.
These are private committed bytes for one CPU process, not physical RAM,
the complete Electron tree or a multi-head capacity result:

| Selected head | Ready private MiB | Final private MiB | Neutral / happy seconds per 12 frames |
|---|---:|---:|---:|
| Claire | 275.03-275.08 | 375.45-375.46 | 0.434-0.476 / 0.843-0.943 |
| Native MPFB | 327.62-332.32 | 387.27-387.34 | 0.603-0.629 / 1.210-1.276 |
| Actual Mark | 223.91-225.92 | 320.12-320.54 | 0.387-0.418 / 0.724-0.764 |

Claire and MPFB load only Claire's network; Mark loads only Mark's network
and no MPFB/reference adapters. The empty manager uses 18.95-19.23 MiB and
imports none of NumPy, ONNX Runtime or the engine. Repeated same-expression
motion hashes match exactly. Two-second idle samples consume zero or
0.015625 process-CPU seconds; that is a bounded sample, not zero lifetime cost.
Startup varies, including Mark's 20.63-second first and 7.07-second second
sample. No causal inference-speed improvement is claimed.

Receipts are `native-parity-perf-01-claire`, `-mpfb` and `-mark` under the
ignored qualification directory. They precede the final one-time native hair
clearance correction, which does not change the selected neural identity.
Do not compare these after-generation lifetime peaks with an older
startup-only peak as though they measured the same interval.

The actual six-model `native-parity-sessions-03` lane passes shared controls,
speech, independent clocks, cancellation, CLI, external ownership, parent-death
cleanup and descriptor removal at the existing gates. Run02 first exercises
all six renderers but later times out waiting for a CLI-created Claire to
become ready; its cleanup also exceeds the existing gate. The cause remains
unproven. A later pass is not a lifecycle fix: vr-64 stays open. New timeout
diagnostics retain named-session startup status rather than silently extending
timeouts. Failed receipts remain alongside passing ones.

Actual Claire/MPFB/Mark software-WebGL checks additionally exercise every
presentation's cheekiness enable/half/zero/off/restored pixels, feature colors,
blinks and bounded geometry ownership. Zero/off restores the underlying
motion, with no new geometry uploads or retained buffer growth. Fixture,
actual-model, silent browser and human listening/accuracy evidence remain
separate.

## Distinct offline voices and session allocation (vr-68)

The owner needs to distinguish simultaneous chats by sound, not by inspecting
which identical Hazel head is speaking. The selected solution adds an explicit
optional **28-style English Kokoro v1.0 INT8 pack**, retains installed Windows
voices and does not infer a voice from a model's apparent identity.
[The authored comparison](../research/local-voices.md) covers Windows, maintained
Piper, Kokoro/ONNX and sherpa-onnx, primary sources, exact hashes and separate
model/wrapper/phonemizer licenses. It is a practical selection, not a universal
quality ranking or a claim that the optional stack is all permissively licensed.

```mermaid
flowchart TB
    Catalog["Metadata-only voice catalog"] --> Allocate["Reserve an unused session voice"]
    Allocate --> Choice{"Selected provider"}
    Choice --> Windows["Existing RAM-only System.Speech"]
    Choice --> Local["Lazy local child / verified INT8 model"]
    Local --> PCM["24 kHz finite mono / bounded duration"]
    PCM --> Resample["SoXR to 16 kHz signed PCM"]
    Windows --> Shared["Shared EQ and padding"]
    Resample --> Shared
    Shared --> Face["Selected face model + same audio clock"]
```

### Metadata does not imply resident models

`local_voices.voice_metadata` and `voice_pack_status` load no numerical/TTS
stack. Missing optional setup has an explicit notice and leaves Windows voices
available. First actual local speech starts `SpeechWorker(local=True)`;
`LocalSynthesizer.synthesize` verifies both complete asset hashes before
constructing a CPU-only ORT session. Two intra-op threads, one inter-op thread
and disabled CPU arena bound unnecessary warm retention. Every style uses that
same neural session; the NPZ supplies the requested style, not28 networks.

The child is reused between Kokoro styles. Subsequent Windows synthesis closes
it; local failure discards it and propagates an error without voice substitution.
Host close releases both worker paths. Merely choosing Windows in the menu does
not immediately evict the child before another synthesis. Several warm heads
still mean several local models; this slice does not implement a global broker.
Model/style assets stay ignored, pinned and explicitly installed. No runtime
download, transcription, microphone, cloning or speech-file export is introduced.

### One waveform and explicit capability differences

The optional engine produces24-kHz mono. Invalid/nonfinite/empty output or
speech over25seconds fails before publication. SoXR resamples to the existing
16-kHz signed-16-bit interface; `finish_speech` applies the same bounded EQ and
silence padding. The final waveform drives both motion and playback, preserving
audio-clock ownership for all six head choices.

The existing speed control maps -5..5 to0.5x..2x. Kokoro pitch/emphasis are not
implemented: selecting it visibly resets them to0/none and disables them,
including after busy/unlock/reset paths. API combinations with unsupported
settings fail. Bass, treble and volume remain available. Facial emotions are
still explicit motion controls, not expressive neural TTS or detected feelings.

The existing280-character/25-second limits and45-second worker timeout remain.
Input and output lines are bounded. Cancellation discards an in-flight result;
it does not instantly stop synchronous inference. Failed, stale or cancelled
work must not replace the successful speech/clip cache. Restart loses unsaved
voice/control choices and warm neural state; it never replays old speech.

### Allocate distinct defaults, do not silently revoice peers

`SessionManager.create` enumerates voices lazily, serializes creation, reads
current selections and reserves voices of its own still-starting children.
Automatic creation picks unused Kokoro styles before unused Windows voices.
Explicit occupied/absent startup choices and exhausted inventory fail.
Unverifiable external occupancy blocks allocation rather than guessing.

`AgentBridge.snapshot` reports the actual voice and an omitted CLI `say --voice`
now uses that selection instead of resetting Hazel. Manager cards identify it.
Manual later duplicates are permitted but visibly marked **shared voice**;
this is not a distributed lock against other managers/owners changing settings.

### Evidence and performance tradeoffs

`local-voices-01` synthesized all28 styles in RAM, with28 different nonempty
bounded PCM hashes and one reused local child, then Windows speech and teardown.
Its first synthesis was8.081seconds; subsequent median5.107seconds,
range4.127..18.380seconds. These are shared-machine sequential observations,
not independent listening acceptance, instant response or a Piper comparison.

The resource probe initially measured only a small Windows virtual-environment
launcher. That receipt is explicitly corrected and retained. The corrected
process-tree baseline measured311.92 then444.07MiB private bytes after two
styles. Disabling ORT's CPU arena measured190.05 then189.97MiB in the same
two-style sequence, with zero process-CPU seconds in a1.5-second idle sample.
First/warm wall times17.517/7.119seconds were not speed improvements; the
tradeoff is lower retained allocation, not a fabricated universal acceleration.
These numbers exclude the face engine, Windows worker, Chromium and manager.
Exact owned process handles confirm the **entire** optional tree exits on
Windows synthesis, not merely its launcher. Receipts:
`local-voice-resources-01` (invalid scope), `-02` (baseline), `-03` (arena off).

Actual `local-voices-native-01` uses disposable profiles/descriptors and real
Claire/Mark heads. It confirms different Heart/Bella defaults,28 options,
Windows prosody, disabled/reset local controls, local speed/EQ into actual
face playback, current-selection requests, cancellation and visible manual
collision warnings. CLI creation/configuration/speech/close, external-owner
survival, manager death cleanup and descriptor removal also pass. All audio
is muted; this is environmental technical qualification, not human listening,
phonetic accuracy, subjective preference or an eight-head throughput guarantee.

Final `local-voices-final-01` repeats all 28 voices with the shipped arena-off
configuration. Every PCM hash matches the initial run; retained tree-private
memory stays 190.15..191.37 MiB, one worker is reused and its complete tree exits.
First synthesis 7.970 seconds; later median 5.685 seconds, range 4.494..24.474 seconds.
Between-case process-tree queries are outside these wall times. The final
1.5-second idle sample uses zero process-CPU seconds. These remain bounded
shared-machine observations, not universal latency, physical RAM or human
listening claims.
