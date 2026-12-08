# 12 - Milestone 2: a shared face with an accountable desktop

**Milestone date: 7 December 2026 (Asia/Kolkata). Source version: v1.2.1.**
The first functional milestone remains [v0.1.0](../releases/v0.1.0.md).
The later first-public-release designation, v1.0.0, is not a renumbering of
that milestone. This chapter explains the second functional milestone, not
a replacement edition of the frozen M1 journal.

## What changed in the mental model

M1 established a local sentence-to-speaking-face workspace. M2 makes the
physical head the shared resource boundary: several opted-in chats can use
one warm model, selected voice, renderer and audio owner. A chat owns its
membership and request, not the physical window. The Manager owns admission
and attribution, not another inference engine.

```mermaid
flowchart TD
  Clients[Explicitly opted-in chats] --> Membership[Private scoped membership]
  Membership --> FIFO[One bounded per-head FIFO]
  FIFO --> Profile[Snapshot and apply sparse visual profile]
  Profile --> Voice[Owned local Kokoro style]
  Voice --> Motion[Selected Claire or Mark neural identity]
  Motion --> Player[One audio-clocked renderer]
  Player --> Views[Four presentations and selected hairstyle]
  Manager[Metadata-only Manager] --> FIFO
  Manager --> Resources[Owned-process resource sampler]
  Resources --> Graphs[Overview plus expandable charts]
```

The implementation boundaries are `manager.py:SessionManager`,
`shared.py:SharedHead`, `agent.py:main`, `agent-player.mjs:startAgent` and
`desktop/main.cjs`. Use [chapter10](10-desktop-overlay-and-gaze.md) for the
individual state machines; this chapter joins their design consequences.

## Sharing is not overlapping playback

A head admits at most32clients, eight queued jobs and one active job. Each
client has at most one outstanding request. Selecting a named compatible
idle head preserves its current identity; omitting the name opens a120second
Manager choice. No answer creates a new head, whereas cancellation abandons
that choice. Inventory failure is not an empty inventory and cannot authorize
fallback creation.

`--speaker` supplies the sending chat's readable attribution. Verona prepends
it inside the same queued utterance, so attribution and message cannot be
separated by another client's job. A UUID is a private identifier, not a
sensible spoken name. Labels are caller-supplied, not authenticated host titles.

Sparse visual profiles snapshot at admission and apply just before speech.
Omitted fields remain shared/sticky; they are not private visual baselines.
Presets apply before explicit numeric brow overrides. Voice ownership,
pinning and creation-time policies are not profile fields. Leave/Stop affect
only that client's work; trash closes the physical head for everybody.

The latest request identity/result lives in RAM, not durable exactly-once
storage. Losing a response after dispatch means **uncertain**, not permission
to submit again. Backpressure never becomes another head or speech retry.

## Seven shapes, two neural identities

The catalog now includes Aster, Rowan, Kestrel, Vale, Linden, Onyx and Akari.
Only actual Mark selects Mark's network, conditioning and PCA; the other
shapes use Claire motion plus their selected adapter or authored sculpt.
The metadata-only Manager loads neither neural identity.

Akari is now a production choice, not merely the old study GIF. Its complete
pose warp coordinates skin, attached brows/lashes, optics, layered violet bob
and toon shading. The original hairstyle retains legacy ID `claire`, whose
label is model-aware: Akari layered bob on Akari, Claire waves elsewhere.
Neither Japanese speech nor a newly trained anime identity follows from that
integration. Supplied GLB studies remain review-only and absent from creation.

All seven share Surface, FaceMesh, FaceDot and UniformPolygons, gaze/blink,
framing, colors and applicable controls. Presentations are rendering choices,
not independent neural models. FaceDot samples a surface; UniformPolygons is
a surface-space grid, not quad retopology. New Mark defaults to textured curls
fade, while Akari defaults to shaded Surface with visible original bob.
Existing head choices do not change automatically.

## Voice, expression and privacy have different owners

Kokoro is the only active speech provider. Its28English style labels come
from the upstream pack, independently of head shape. Each physical head
holds OS-backed style locks for selection and replayable audio; a cache hit
or override cannot borrow another head's voice. Shared chats deliberately
share the head's selection. Microsoft speech remains archived source.

Facial expression is explicit conditioning of the selected neural motion.
Neutral plus ten named single expressions are supported. The actual message
and situation determine their use; routine technical updates do not need a
demonstrative smirk. Facial emotion does not make Kokoro emotionally expressive.
The gallery deliberately authors expression demonstrations and labels them
as demonstrations, not inferred feelings.

The280character request boundary remains. Active playback/default CLI waiting
has no arbitrary elapsed cutoff; Kokoro generation separately has one90second
watchdog. Explicit finite timeout still cancels. Chunked IPC, queue capacity
and cancellation cleanup stay bounded. Removing a duration policy did not
remove physical resource limits or create a speech retry.

Spotify ducking is another ownership problem: only desktop Spotify is reduced
to one saved Manager-wide target,10%by default, during actual native speech.
Overlapping heads share the lease and the final one restores the saved level,
unless a distinguishable user change takes precedence. Master volume, other
applications, mute and playback are untouched. Uncertain writes/restoration
require journal inspection, not optimistic success or repeated mutation.

## A smaller window must preserve the projection

Cropping transparent space is not resizing the face. The native shell retains
the virtual600reference-height projection, offsets the canvas beneath a
geometry-aware crop and uses the same offsets in cursor inversion. Selected
geometry, packed motion extrema, permitted turns and cosmetic displacement
define conservative bounds. Pointer movement does not scan the full mesh or
resize the operating-system window every frame.

The collapsed53x32glass capsule separates a13x30dotted drag target from its
38x30sliders button. The owner first requested a wider grip, then reduced
that unactivated candidate to20%width. The final dimensions preserve that
supersession instead of quietly keeping the attractive earlier candidate.
Native drag regions move the owned window; no cursor warping is involved.

Glass controls use authored alpha, reflections and local text backings.
CSS cannot blur unrelated desktop applications. X/Escape/blur dismiss controls;
red trash closes the head. Errors stay in controls rather than across the face.
Accessibility modes use solid treatments.

Windows all-desktops pinning is separate from Always on top. Electron's
cross-workspace method is a Windows no-op, so the bounded bridge verifies
HWND/PID, pins the owned shell view and reads actual pin state. Manual unpin
is respected; controls inherit the parent's current state. Private Explorer
interfaces remain a platform compatibility risk, not a universal OS guarantee.

## Measure the owner tree, not an attractive percentage

The Manager's resource view displays eight graphs together for Overall,
Manager and each head: CPU, resident RAM, private commit, read/write rates,
threads, handles and process count. Clicking a graph expands that same history.
Head stills are demand-only captures of the owned renderer, not desktop images.

CPU is cumulative process CPU divided by monotonic elapsed time and logical
processor count. A baseline is unavailable, not zero. PID plus creation time
prevents reused processes inheriting another head's readings. Overall unions
verified process identities; it does not add already-overlapping head totals.
Summed working sets can count shared physical pages more than once. Private
commit is not resident RAM; I/O includes pipes/devices, not only physical disk.
Ordinary shared-browser rendering and GPU/VRAM are explicitly excluded.

The browser retains at most60samples/group, uses real timestamps and breaks
curves across missing readings or long gaps. A cached response is not a new
measurement; opening the view does not fabricate earlier RAM/I/O history.
Sampling is demand-only, not a hidden permanent monitoring service.

![Production Manager overview and expanded charts](../media/showcase-vr127-resources.gif)

*Figure 12.1 - The current production UI over deterministic API fixtures:
overview, process details and expanded/narrow charts. The illustrated numbers
are not the live machine's readings; held states do not imply continuous
recorded interaction.*

### Hair physics is a bounded dynamical system

**Historical M2 mechanism:** the following describes December7's vr-126.
The owner's December8 feedback supersedes moving short tops and uniform
lower-hair sway with [long-only inertial bending](10-desktop-overlay-and-gaze.md#long-only-inertial-bending-vr-129).
Both short fades are now rigid in the corrected source. The GIF and numbers
below are not evidence of the corrected mechanism or visual acceptance.

Two damped modes driven by head rotation deform existing hair in the shared
shader. Crown anchoring, smaller/stiffer short tops and fixed stubble avoid
turning the whole hairstyle into a loose rigid helmet. Analytical normal
correction and maximum crop displacement must match that same deformation,
including the order before Akari's nonlinear warp.

The existing RAF runs until settling, then sleeps. At most six substeps/draw
and a50msintegration cap bound work; suspension gaps reset rather than replay.
There are no new geometry attributes, hair buffers, frame histories or timers.
This is secondary sway, not strand/face contact or wind simulation.

The matched December7 warm Claire/Kokoro/Electron ABBA qualification measured
moving resident medians998.479MiB off/999.592MiB on, private commit
701.945/703.217MiB and whole-machine CPU1.835%/1.652%. Both median frame intervals
were16.7ms. Lower sampled CPU is not a speedup, and the observed1.113MiB RAM
difference is not a fixed allocation promise. The full method, reversed idle
memory differences and exclusions remain in [chapter10](10-desktop-overlay-and-gaze.md#measured-cost-not-a-promise).

![Same head turn with hair sway off and on](../media/showcase-vr127-physics.gif)

*Figure 12.2 - The production spring/shader on a deterministic showcase clock,
off then on with the same authored turn and a settling interval. This silent
sampled comparison explains the deformation, not its performance cost or
collision correctness.*

## Maintenance is a transaction, not a restart button

Protected logical replacement preserves the broker/FIFO, finishes active
speech and restores available controls while keeping the logical name.
Full Manager recommission additionally drains/fences admissions, checkpoints
configuration/membership metadata privately, proves original owner exit and
restores all captured memberships/profiles centrally before publishing success.
Old speech/audio is never replayed. Placement, current clips and inactive view
caches cannot be preserved.

Every joined client enrolls for lifecycle metadata automatically. A passive
supported host waiter delivers it; awareness acknowledgement is not playback.
The host authors one fresh normal-FIFO catch-up. Updating source or a skill
cannot wake an unregistered legacy chat. That zero-prompt legacy-delivery
requirement remains explicitly blocked, not fulfilled by M2 publication.
Manual close is terminal; changed/unknown owners are never adopted.

## What a fresh showcase and release actually establish

The [media receipt](../media/README.md) distinguishes newly sampled production
draws, actual production-UI fixtures and historical evidence. Captions are
authored whole phrases, not word-aligned subtitles. Silent GIFs are neither
audio containers nor frame-rate, likeness or phonetic acceptance tests.

The [release transaction](../releases/README.md) packages the exact dispatch
commit, verifies canonical Git members, stages one new draft and downloads all
three assets before publishing. Push success alone does not publish a release.
Models, voice packs, private effects, credentials, raw captures and local PDF
editions are excluded. Existing tags/assets and frozen editions remain exact.

The milestone is a source/product capability boundary, not a turnkey installer,
stable API promise, clean-machine qualification or accepted human articulation.

The first v1.2.0 publication attempt exposed a boundary hidden by the local
API fixture: a draft was not available at the published-tag lookup endpoint.
Its complete draft/tag/assets remain untouched. The distinct v1.2.1 publisher
retains draft creation's numeric ID before verification; no automatic recovery
or mutation retry was added. The journal preserves that failure and correction.

## Retain evidence without retaining every intermediate

The December8 local cleanup separates authored source, published artifacts,
compact receipts and regenerable capture payloads. A folder being ignored or
named qualification is not sufficient permission to delete it: a running head
may still depend on its candidate snapshot. All such snapshots, installed
models/dependencies/tools, reports, current public assets and frozen books
were excluded.

Reviewed indexed sequences retain first/middle/last samples per prefix.
Fixed-synthetic gallery motion/audio can be regenerated with the documented
capture tools, but compact success/failure receipts and encodings survive.
Duplicate media requires exact equality with a retained original. Historical
source ZIP members were checked against reachable Git objects; text differing
from the canonical blob had to match exact Git-filtered output, not blanket
newline normalization that could disguise changed binary data. Git's batch
filter header reported canonical size while returning expanded CRLF bytes;
direct streaming checks removed that framing assumption. The separate release
download matched its published SHA-256 and retained verification receipt.
No remote release or tag changed.

An exact per-file manifest binds size, modification time and SHA-256 before
removal; retained hashes and deleted-path absence are checked afterward.
Partial deletion logs are inspection boundaries, not replay instructions.
The single reviewed run removed3,258files/4,914,064,590logical bytes
(4.5766GiB); all19,795protected files remained exact, including current media.
A fresh metadata-only scan measured12,749,874,910bytes/50,594files, no errors
and ten intentionally skipped junctions. Logical removal differs from allocated
disk savings and a concurrently changing drive's free-space delta.

Retained provenance describes historical checks; it does not claim that every
pruned raw sequence can still be replayed without recapture. The same shared
head/membership remained responsive, without restart or configuration changes.
The compact ignored receipt is `.local/cleanup-20261208.json`; vr128 records
categories and exact manifest identity. This maintenance does not produce a
new frozen book edition or another source release.
