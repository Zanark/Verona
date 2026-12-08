---
name: verona
description: Use Verona as an explicitly opted-in local speaking face. Multiple chats share one warm head with a bounded speech queue and scoped cancellation; separate heads remain explicit options. Covers six models, offline voices, hairstyles, controls and opaque-default mouths. Use for "use Verona", "speak through Verona", "share a Verona head", or customization. Not permission to narrate secrets, interrupt another chat, install dependencies, or activate recording.
---

# Verona: recognizable heads, independently scoped chats

## 1. What Verona is and is not

Verona is a Windows-local prototype: text becomes explicitly installed offline
Kokoro audio and an audio-clocked animated 3D face. Microsoft speech is archived,
not selectable or a fallback. It uses CPU neural
motion, an Electron/WebGL2 head window and one loopback session-manager GUI.
An opted-in chat uses the head the user explicitly names. Any explicitly
chosen head can be shared. Chats on that head share its model, voice worker,
colors, window and audio clock, while each
chat retains private membership and cancellation identity. This avoids
duplicating those resources, not the inference work for each new sentence.
If no head is named, the manager asks which existing head to use for120seconds,
then creates a new one if unanswered. No existing heads means create immediately.
New automatic names are eight-letter, pronounceable coined proper names from
65.6millioncombinations, not a short fixed list or GUID. The generator keeps no
name history; existing/retired names are excluded, historical repeats remain
probabilistic. Existing heads such as Arlo keep their names. Client/job UUIDs
stay private machine identifiers, not head names.

It is **not** a built-in assistant, microphone listener, transcription service,
conversation scraper or cloud TTS service. It does not automatically narrate
other sessions. Importing recordings, a conversational assistant and accepted
human-accurate articulation are not established features. Do not claim a face,
emotion, female identity or pronunciation has passed human acceptance.

Installing or reading this skill alone does not start Verona or authorize
speaking. Act when the user requests it for this chat. Keep written answers;
speak concise useful summaries, not every log line or tool result. Never send
secrets, capabilities, private incident payloads or raw conversation to speech.
Remote agents need actual command execution on this Windows machine; a skill
cannot make their remote loopback reach the user's speakers.

## 2. Locate a prepared checkout before running anything

Use the checkout path supplied by the user or this session's trusted context.
On the author's machine it is `C:\devdesk\homedesk\Verona`; that is an example,
not a universal install location. Verify the target's `README.md`, `AGENTS.md`,
`VeronaAgent.cmd`, `verona\agent.py` and `docs\prototype-guide.md`.
Do not search whole disks or assume the current project is Verona.

Use a process-local preamble like this, replacing the root when appropriate:

```powershell
$VeronaRoot = 'C:\devdesk\homedesk\Verona'
$Agent = Join-Path $VeronaRoot 'VeronaAgent.cmd'
$Python = Join-Path $VeronaRoot '.local\cpu-env\Scripts\python.exe'
```

Shell variables and working directories may not survive between agent tool
calls. Repeat the preamble in each fresh shell; use absolute launcher paths.
Use Verona's existing CPU environment, not another project's Python.
The prepared app also needs its pinned model/native assets, explicit Kokoro
pack/dependencies and local Electron. A skill contains none of those dependencies.
On missing setup, report the exact missing prerequisite and follow the
checkout's guide only with setup permission. Do not automatically download
models, run installers, change a global Python environment or execute a Maya
scene. No camera, microphone, admin rights or cloud speech is required.

## 3. Choose a head and reuse one manager

Use the manager inventory/recovery instructions below first. Do not silently
migrate or close an existing dedicated head. Explicit user selection authorizes
sharing it only when its native host is ready, idle and supports the broker.
If an old running manager
does not recognize `join`, report the version mismatch and coordinate an
operator-authorized switch; never restart other sessions or create a fallback
head. Reading this skill is not permission to narrate.

Use **your actual host session UUID**, without hyphens, as `$Client`. Never copy
an example/peer UUID. If unavailable, generate one once and retain it privately.
`$Agent` is the absolute launcher established in section2.

```powershell
$Client = '<this-chat-session-uuid-without-hyphens>'
& $Agent list
& $Agent join --client $Client
& $Agent shared-status --client $Client
```

If the user names a head, use `join --client $Client --head Arlo` with the exact
inventory name, not `Arlo` blindly. Without `--head`, `join` opens the manager's
choice UI when heads exist and waits at most120seconds for the choice.
Tell the user the manager is awaiting selection; **do not substitute an
indefinitely blocking chat question for this timed UI**. The user can choose
any listed ready/idle compatible head or New head. The still-running client
creates a new head after the deadline if no selection was made. Empty inventory
creates one immediately. A failed/unavailable inventory is not empty.
`--no-open` uses an already-open manager; `--new` explicitly creates a separate
head. Ctrl+C cancels the pending choice and its automatic creation. A stopped
or disconnected client does not secretly spawn a timed head in the background.

Automatic names avoid existing descriptors and starting/live owned names.
Keep the returned `session` name privately; resume the same membership instead
of repeatedly asking/creating. Joining an existing head never changes its
model/colors/voice or creation-only policies. `join` creation flags apply only
to a newly created head; the default is a uniform random variant among all
seven supported IDs, normal performance and opaque mouth. Repeats are possible.
Omit `--model` or use `--model random` unless the user requests a specific
new-head model. An explicit ID stays fixed. Random is resolved once on actual
creation, not on reuse, polling, reload or restoration; it does not randomize
voices/colors or load all seven models. Existing heads reject creation overrides on initial explicit joining.
Honor the user's requested new-head choices; do not infer them from a name.
Readiness is not membership: the `join` response includes `head.ready`; while
starting, use bounded manager `inspect` for the returned name as in section6.
Never recreate merely because it is still starting.

```powershell
$OutputEncoding = [Text.UTF8Encoding]::new($false)
$JobId = [guid]::NewGuid().ToString('N')
'The build is ready.' | & $Agent shared-say --client $Client --speaker $Speaker --id $JobId
# Inspect a lost/uncertain response; never automatically resubmit:
& $Agent shared-status --client $Client --id $JobId
# Cancel only this chat's known request:
& $Agent shared-stop --client $Client --id $JobId
# When this chat no longer needs narration (does not close the head):
& $Agent leave --client $Client
```

Before speaking, set `$Speaker` to **this sending chat's actual readable name**,
not its client UUID, the head name or model name. Both `say` and `shared-say`
require `--speaker`. Verona adds `From <name>. ` to the stdin update exactly
once per CLI call; do not add another announcement yourself. This is one
utterance/queue item, so another chat cannot slip between its name and update.
The label is caller-supplied attribution, not authenticated Agency identity.
Do not scrape transcripts or invent a title-discovery API. If the actual title
is unavailable, ask the user once for a readable spoken label and retain it
privately. Never guess a project/persona title or pronounce the UUID instead.
Labels must be printable single-line names of 1-60 characters with a letter;
UUID-shaped labels, including embedded UUIDs, fail. If a real title exceeds
the bound, request an approved shorter spoken label rather than truncate it.
Attribution counts toward the combined280character request limit.
Shorten the update when needed; no splitting or silent truncation.
A renamed chat uses its new label only for future jobs with new request IDs;
queued work/current-ID fingerprints are not rewritten. Existing managers/heads
need no restart for this CLI-side prefix. GUI/operator API speech is unchanged.

Keep the client/job IDs privately before speech. Credentials are generated in
`%LOCALAPPDATA%\Verona\clients\<client>.json`; never print, publish or hand-edit
them. They are scoped cooperative controls, not isolation from hostile code
running as the same Windows user. No token belongs on a command line.

Each head's RAM-only FIFO admits32clients, eight waiting jobs plus one active, and one
outstanding request per client. Speak concise summaries and await completion.
Queue full/busy is explicit backpressure: report it, do not loop/replay,
interrupt a peer, chunk a backlog or start another head. Queue/readiness expires
after180seconds; active speech has no fixed duration budget. Explicit Stop,
leave and shutdown still cancel, with a100second cleanup watchdog.
`shared-say` has the normal speech flags and waits for terminal playback;
exit0 means completed, not merely queued. Omitted voice uses the shared native
selection; participants should not override it without the user's direction.

`shared-stop` and `leave` cancel only your request; active leave completes
unregistration after terminal cleanup. Leaving never closes the shared head.
Global colors/settings and Close are operator-wide; use them only when the
user explicitly directs that change, not merely because this chat joined.
User-directed per-chat visual profiles and authorised replacement are
available as described in section7. Generic manager Speak/Stop are disabled
for this head. Ordinary direct/manager speech/cancel cannot bypass the broker.

Only the latest result/input fingerprint per client survives in RAM. Lost or
replaced IDs are unsafe to replay; there is no durable exactly-once history.
A post-dispatch transport/protocol failure marks `uncertain` and halts the queue;
inspect and coordinate operator recovery, never assume nothing was spoken.
Unplanned Manager restart loses membership/queue/results. Only the explicitly
prepared recommission protocol below lets Verona restore every captured joined
membership and sparse profile centrally. Clients never rejoin themselves.
It never restores old jobs.
No automatic fallback, retry or dedicated-head migration.

**An operator's close/removal is not a request to recover.** Every joined client
is enrolled automatically; supported host transports deliver terminal lifecycle
metadata. A host without delivery discovers closure on its next command.
Stop narration and report that state.
Do not run plain `join`, `join --new`, create a substitute, restore a retired
name or replay the interrupted text without a fresh user request. The updated
manager lists `retiredHeads`; named creation/join reject those names and
automatic naming skips them, including after restart. An old running host
cannot be made aware by merely updating a skill.

### Joining subscribes automatically; host transport delivers fresh FIFO catch-up

Every successful join automatically subscribes that client on the Manager.
There is no second subscription action, and membership recovery never depends
on a client listener. Verona publishes one bounded per-head feed to all members
and centrally restores all captured memberships/profiles during planned refresh.

As part of using the head, the host adapter must establish one passive delivery
waiter using **this host's approved background-command completion facility**.
Do this automatically, not as another user opt-in or manual subscription step:

```powershell
& $Agent shared-watch --client $Client --seconds 86400
```

Keep its returned host task ID privately. Confirm `listening:true`; enrollment
already happened at join, even without a waiter. This is a
bounded Windows directory-change wait, not HTTP polling, a scheduler, a
microphone or a hidden daemon. It occupies no Manager request slot. Do not
start a second listener, repeatedly poll it, or block the current task waiting
for an event. Keep it running across user turns using the host's supported
long-lived facility, with required approval. The skill does not invent an
Agency callback, OS-notification injection, outbound ACP prompt transport or
authority to wake some other host. If this host cannot resume on completion,
say automatic catch-up is unsupported there; do not promise it or install hooks.

On background completion, read the complete final JSON. For
`kind:recommissioned` with `summaryRequired:true`, the listener has verified
the signed old/new manager and head instances. Protected replacement retains
membership; planned full recommission restores memberships and profiles inside
Verona **before** publication, including members whose transports are absent.
The waiter only verifies and delivers; it never calls join, edits profiles or
speaks. Private membership metadata includes credentials, never transcript/audio.
No other head is created on failure. Lost replies/changed owners/stale events require
inspection, never replay.

Retain `eventId`, acknowledge awareness once, then author **one new, short,
public-safe summary of this chat's relevant progress so far**:

```powershell
& $Agent shared-event-ack --client $Client --event $EventId
# Retain a fresh speech request ID, then submit your newly authored summary:
'A fresh concise catch-up, not a replay of earlier speech.' |
  & $Agent shared-say --client $Client --speaker $Speaker --id $JobId
```

Acknowledgement records awareness, **not playback or user acceptance**. Await
normal FIFO completion. Preserve the eight-waiter bound and one outstanding
job/client: on explicit queue-full defer/report rather than spin, interrupt,
split a backlog or create another head. On uncertain acceptance inspect the
retained speech ID. Never derive catch-up from saved audio, scrape another
chat, submit a cached sentence or narrate secrets. A host crash can lose a
notification; the latest local receipt aids inspection, not exactly-once
conversational delivery. Do not repeat an already acknowledged event's summary.

After handling one event, re-arm one listener while this chat remains opted
in. On `subscription-expired`, re-arm only at a natural active boundary; no
timer/model polling. On `closed`, `left` or `refresh-failed`, do not rejoin,
create/replay or narrate a success. Report/inspect the terminal state.
Manual Close remains terminal. All clients joining an updated Manager are
automatically subscribed, but an already-running host still needs to load its
delivery adapter. Editing a skill cannot make an arbitrary chat host wake.

For explicitly coordinated **first adoption only**, an operator may use
`shared-watch --client $Client --adopt-legacy --seconds 1800` before the old
Manager is upgraded. It verifies only this client's existing membership/profile
and covers the next explicit full recommission. It cannot retrofit old
protected-replacement events or recover already-lost legacy identities. Do not silently fall
back to this flag after ordinary subscription failure.

During operator maintenance, ordinary startup/join/speech/configuration fail
explicitly. `list`, `doctor`, status and scoped cleanup remain available where
their owner is reachable. Never delete or bypass the private maintenance
latch/retirement records, restart another chat's head or treat unavailable
inventory as empty. Only the operator's maintenance operation may release its
own latch or explicitly restore a name.

The head's compact menu uses custom translucent glass, not Windows acrylic.
Its collapsed entry is one59.5x32glass capsule: drag the19.5x30dotted area to
move the head or click the sliders icon for controls, not two dot buttons.
The owner's latest correction widens the previous13pxgrip by exactly50%,
without shrinking the separate38x30sliders action.
Managed native bounds crop empty window space while preserving face projection
and full allowed movement. New Windows windows default to actual per-window
Show this window on all desktops, separately from Always on top. Manual unpin
is respected; new controls inherit the parent's current state. Private Explorer
interface failures stay inside controls and require inspection, never retries.
Only compact head/model details remain in its header, without duplicate product
branding. Cohesive duotone vector icons, centered zoom and a labelled100%reset
sit above opacity/Always on top and the explicit Verona Manager action.
Overlapping windows toggle topmost (blue on, muted off); red trash closes the
head for all joined chats. The top-right X/Escape/blur/the toggle dismiss only
controls. The dotted grip moves the head and panel together, not just the
popup. The opacity input keeps native range/keyboard behavior beneath a glass
thumb/filled track, with confirmed focus retention. A raised hover/keyboard-focus
lens must not enlarge the window or move targets. Manager opens only a
verified existing manager, never starts or repairs one. Pending/errors remain
visible; timeout/unconfirmed opening requires browser/doctor inspection, not
automatic replay. Source updates do not replace already-running native hosts;
coordinate any restart explicitly. The controls popup owns no speech/audio/face.
CSS cannot blur unrelated desktop windows; no capture fakes the material.
Reduced transparency/forced colors have solid treatments. The optional fixed-line
HTML/WAV audition export is `python -m verona.voice_report --output <NEW-private-directory>`
using the prepared Python, not a running head. It is an explicit export, never
permission to persist conversation. Desktop observation remains research only.

### Dedicated-head alternative and common manager recovery

The ownership/create instructions below apply **only to an explicitly chosen
dedicated head**. Manager inventory, `doctor` and guarded startup also apply
to the shared path.

1. Prefer `join --new`, which chooses an unused one-word proper name atomically
   within the manager's selection lane. For explicitly requested manual legacy
   creation, choose an unused proper name from inventory, not a UUID, suffix
   chain or model label. Legacy technical names remain readable; never rename
   a running head merely to enforce new naming.
2. Record your head's exact name, model, five colors and current request ID in
   this chat's permitted private context when available. Do not create a
   cross-project context store or public transcript to do this.
   On resume, reuse that recorded name, including an owner-approved social
   persona name. Do not reconstruct the old UUID-derived descriptor after a
   rename or create a duplicate merely because that obsolete name is absent.
3. Inventory the manager:

   ```powershell
   & $Agent list
   ```

   This returns active session names, states, model/appearance and the model
   catalog. It does not transfer ownership of existing heads. Never take over
   a matching name merely because it looks convenient.
4. On an inventory failure, run `& $Agent doctor`. This is a read-only bounded
   status/process probe; exit 1 means unhealthy, not an empty inventory.
   `code` distinguishes absent/invalid/unreadable descriptors, connection refusal,
   connect/response timeout, connection loss and authentication rejection.
   A descriptor is not a running manager. `descriptorProcess` is `exited`,
   `running-or-reused` or `unknown`; only an exited owner plus a pre-request
   connection failure sets `recoverable: true`. Never print descriptor contents.
   After explicit user opt-in, an absent manager can be
   started through `Verona.cmd` (opens the one GUI), or as this long-lived
   command when the agent does not need to open a browser:

   ```powershell
   Set-Location $VeronaRoot
   & $Python -m verona.manager --no-open
   ```

   An explicit launch safely recovers a verified exited owner's leftover
   manager descriptor before starting; it reuses a responding ready manager.
   Live/reused/unknown owners, invalid descriptors, responding wrong endpoints
   and changed ownership block recovery. No process is killed or head descriptor
   removed. With explicit recovery permission, `& $Agent recover-manager`
   performs only that guarded removal without starting anything. Never use it
   to bypass an unknown owner or hand-delete files. The retained byte-lock file
   `manager-recovery.lock` is normal; its OS lock releases on exit/crash.
   Use your host's approved long-lived/background process facility and verify
   readiness with `list`. Do not run that blocking server as a short foreground
   probe, detach it contrary to host policy or claim it started without a
   response. `list`, `create`, `status` and `say` **do not autostart or recover
   a manager**. Following a response timeout/lost connection, inspect the current
   speech request before retrying; an action might already have started.
   An exited external head stays visibly unavailable; it is not yours to remove.
   Creation excludes it from voice reservation only after confirmed owner exit
   and pre-request connection failure, reports `exitedSessions` and retains its
   descriptor. Live/unknown owners still block uncertain voice reservation.
5. Session B chooses a head explicitly, or uses the same timed selection flow.
   Do not launch a manager or cold host for every reply.
   The existing manager/head must not be reloaded, restarted or focused merely
   for discovery or this skill's installation.

An agent host can alternatively be started with
`& $Agent host --session $Name --model claire` in an explicitly owned long-lived
lane. It is an advanced independent owner, not the normal one-GUI flow.
Manager Exit does not close external hosts; explicitly close only your host.
Avoid this route just to bypass the manager's resource cap or a busy head.

## 4. Choose a model honestly

### Give each distinct physical head a local voice

Shared participants preserve their head's voice. For a first shared creation
or an explicitly dedicated head, inventory voices before selecting one. The manager
reserves unused startup voices automatically from the28-style English Kokoro
pack. Its15female/13male labels come from upstream voice styles, not head shape.
Use `create --voice "Kokoro Michael"` for an explicit unused choice;
occupied/absent startup choices fail. Microsoft speech remains inactive in
`archive\windows-speech`; do not restore it to bypass missing setup.
Do not silently revoice another owner's head. OS-held style locks also reject
collisions from live settings, direct hosts, overrides and cache hits.
Chats sharing one physical head intentionally share its voice.
Omitted CLI `say --voice` respects its current
native selection rather than resetting it to Hazel.

Voice names/options on a ready head are authoritative, not this skill's example.
The pack needs explicit owner-authorized setup documented in the
prototype guide; missing setup fails explicitly, without fallback. Runtime never
downloads models. One CPU model is loaded lazily per local-speaking head and
reused across styles, not one model per voice. One Kokoro worker replaces the
old Windows-parent/neural-child pair; closing the head releases it. Several warm neural heads
multiply memory. Cold synthesis is noticeable; do not claim instant or realtime
responses, perceptually unique voices or accepted pronunciation without evidence.

Voice changes stop/discard old playable clips/previews and wait for protected
server confirmation. A rejected choice leaves the selection unchanged; after
a lost response inspect, never automatically resubmit. Failed inspection
blocks speech until inspected/reloaded. Cached audio retains its style until
replaced/cleared, so an unused-looking style may still belong to that head.
At most selection/clip/preview plus one pending style are retained.
Normal close/process exit releases OS locks; never delete retained lock files
to steal a voice. This protects cooperating updated heads under one Windows
account, not arbitrary code or exported recordings. An incompatible live head
or uncertain descriptor owner blocks unsafe adoption; coordinate explicit
upgrade/close, never restart a peer. Source/skill updates do not refresh
already-imported manager/head modules automatically.

Kokoro supports speed/bass/treble, not implemented pitch/emphasis. Selecting it
visibly resets and disables those controls; unsupported API settings fail.
Facial emotions do not imply expressive vocal synthesis. Cancellation discards
in-flight output but does not immediately interrupt synchronous inference.
Kokoro phonemization includes GPL components; no cloud, cloning or recordings.

### Head geometry

| Model ID | Actual choice and limits |
|---|---|
| `claire` | Original Claire; preserved CPU neural speech face. |
| `mpfb` | Native MPFB topology; bounded Claire-to-native fitting followed by native geometric exaggeration. |
| `mark` | Actual Mark v2.3 topology, network, PCA and conditioning; not Male-SharpJawline. |
| `reference-structure` | Strong MPFB-reference structural fit over Claire motion/topology. |
| `reference-shell` | Historical subtle reference fit, preserved after visual rejection. |
| `male-sharp` | Owner-named Male-SharpJawline, preserved complete-pose sculpt. |
| `akari` | Akari's authored anime sculpt, attached brows/lashes, teal optics, violet layered bob and toon shading over Claire motion. |

These are seven selectable shapes over two neural identities, not seven independently
trained speech models or accepted gender identities. Display names are Aster
(`claire`), Rowan (`mpfb`), Kestrel (`mark`), Vale (`reference-structure`),
Linden (`reference-shell`), Onyx (`male-sharp`) and Akari (`akari`). CLI requests use the IDs,
not display names. Aster's review label is owner-assigned Female; do not infer
gender for other models or use it to choose a voice.

Lyra/Elara, Mira/Selene and Neris/Thalia are six separate supplied-GLB review
candidates, not manager/CLI choices. Never pass those review names as `--model`,
import/download a GLB, or replace a head to imitate them. Akari is different:
vr-119 integrates its original Claire-based anime study into the shared
production player. Use `--model akari` only for requested creation or authorised
replacement; do not switch an existing head merely because the option exists.
Akari uses the installed Claire model and English Kokoro, not Japanese speech
support or a new trained identity. The Milestone 2 README uses a fresh capture
of the integrated production player; the earlier study retains separate
historical provenance. Supplied-GLB studies remain omitted.

Every selectable head shares Surface
(legacy ID `claire`), FaceMesh, FaceDot and UniformPolygons, full/head-neck
framing, neck depth, XYZ/cursor motion, zoom, colors, four procedural
hairstyles and natural blinking. Surface supports transparent polygons and
shaded color/makeup. Native shape is uniformly aligned, not replaced by Claire.
Hair, eyelids and makeup remain cosmetic approximations, not accepted anatomy.
New Mark players start with Textured curls fade (`curly-fade`) and hair on in
all four presentations. Swept quiff fade (`swept-quiff`) is the second short
design. Both have skin-to-stubble tapered sides; the rejected `quiff` and
`side-part` IDs are removed, not aliases. Original waves
and Spiral curls remain available. New Akari starts in shaded Surface with its original violet layered bob visible.
Its original hairstyle uses legacy ID `claire`, labelled Akari layered bob;
that same ID still means Claire waves on other models. The other three shared
hairstyles remain selectable. Other models retain their original
startup style/visibility. Never restart or reconfigure an existing head
merely to apply a new default.
The shared `hair-physics` checkbox enables bounded inertial bending, delayed
tips and turning response only for Claire waves (`claire`, also Akari's legacy
bob ID) and Spiral curls (`curls`). Both short fades remain completely rigid.
The owner's latest follow-up doubles the current long-style displacement:
gain3 over the original field, versus the previous1.5. It does not change
spring timing or add collision simulation.
New players enable it
without changing hair visibility/style. It is an eligible sparse visual-profile
boolean, discoverable through `controls`; disabling restores static hair.
Settling releases the existing RAF; sleep, hiding and resource discontinuities
reset motion. This is secondary motion, not strand/face collision simulation,
wind or a new neural model. Chapter10 records matched measured resource cost;
no exact RAM-allocation, speedup, GPU/VRAM or universal frame-rate claim.
The README uses Onyx for the owner's women hairstyle examples and Mark for men;
this is showcase direction, not a runtime gender/voice restriction.

MPFB (catalog name Rowan) fits conditioned and same-audio neutral geometry
separately, then applies half the shared2x/4x setting: effective1x/2x.
Its selector shows effective values; API/agent requests retain the shared
setting and metadata records requested/effective values separately. Other
models retain their prior gains. Final exaggerated geometry can exceed the
native 0..1 rig envelope; it is not contact-corrected or a lossless reproduction
of unsupported Claire detail. Mark uses only its own network/PCA/conditioning;
Claire heads never load Mark. Sideways cheekiness adds a procedural asymmetric
lip pull only on cheekiness clips. Its live checkbox/strength slider can disable
the cue or restore it without inference/uploads; Stop clears it.
Do not invent a Female/Male selector or gender-dependent voice policy.
The head variant, mouth-transparency and performance-only policy are fixed in
each physical host. For a shared head, change them only through the explicitly
authorised logical-head replacement in section7, never ordinary close/create.
The logical name stays unchanged. Normal heads are the default. Do not
enable performance sleep automatically: only an explicit user choice at
creation permits `create --performance-mode` or `host --performance-mode`.
The New session checkbox starts unchecked. Opted-in heads become10%opaque
while silent and100%while playing; cursor/blink/idle work sleeps. There is no
live performance toggle or settings mutation. Normal opacity remains a quick
setting, overridden by an opted-in head's10%/100%policy. Do not close somebody else's head to switch models or policy without the
user's explicit permission for that operation.

Idle life now owns thirty local actions, including five eye-focused actions
and ten multi-feature composites. The tool chooses/times them, never the chat.
Look-around moves eyes in either cursor mode. Yawns retain the original opaque
mouth by default; only creation-time mouth opt-in permits a wide native-rim
transparent aperture. They use explicitly prepared ignored local effects selected by
voice style (head fallback if unknown). Sneezes use supplied recordings too;
neither effect falls back to synthesis.
Manager `idle-sounds`/`idle-volume` controls mute/level independently of speech
(defaults true/"20", maximum"20"); never raise idle audio above20%.
Automatic yawn audio is rare:10%chance with a minimum ten-minute gap.
Most visual yawns are silent; explicit previews bypass rarity. Missing local
files produce a visible error, never a synthesized-yawn fallback or download.
Keep recordings/derived clips ignored, never push or package them.
The ten-minute interval starts only after successful audio start; explicit
previews also advance it. The history is RAM-only and resets on reload.
Source releases contain no supplied yawn or sneeze recordings. On a fresh checkout,
leave idle sound muted until explicitly authorized local files are prepared
using `scripts\prepare-idle-yawns.cjs` and the prototype guide. The helper
defaults to yawn (at most4.2s); `--kind=sneeze` uses a2.7s bound. Keep existing
yawns intact when adding the two prepared sneeze files. Idle motion
does not require those files. Do not silently replace missing clips or infer
redistribution permission from permission to play/trim them locally.
Do not poll or trigger gestures from the session.
Visual yawn has3x eligible weight, not a guaranteed wall-clock frequency. Performance
sleep suppresses both idle motion and sound; ordinary heads remain the default.

The owner withdrew the old armored character and its Blender study. Do not
recreate it, select its retired ID or restore it from an old release or chat.
Claire and the Claire-only Blender export remain available.

## 5. Mandatory color identity policy for agents

The user wants heads to be **obviously different at a glance**, not merely
different hex strings. Keep the application's freedom to choose every color;
this is an agent selection discipline, not a global palette restriction.
It applies across all active heads, even when their underlying models differ.
It distinguishes physical heads, **not clients sharing one head**. Joining
preserves its colors/voice/settings; never recolor or revoice it to identify
another participant. Apply this policy only to an authorized new physical
head or an explicitly requested customization.

- Set all five colors deliberately: mesh, eyes, hair, lips and eyebrows.
  Prefer vivid, strongly saturated, clearly named color families. Do not
  automatically select pale/pastel, washed-out or nearly neutral identities.
  "Solid" here means decisive RGB color choices, not changing FaceMesh into an
  opaque material or removing the transparent desktop background.
- Never solve a collision by choosing a lighter/darker version of an occupied
  hue. Sky blue versus royal blue, pale pink versus hot pink, or scarlet versus
  burgundy is not the requested distinction. Rotate to a genuinely different
  hue family, and check the rendered result.
- Inventory **all five assignments on every other active head**, not only
  mesh, not only your own model, and not only completed/idle heads. Starting
  heads' requested colors also occupy choices. Avoid matching or near-matching
  accents as well as the dominant mesh. Within your own head, use clearly
  contrasting feature colors instead of five shades of the same family.
- A `null` color means original/model-specific rendering, **not an unused or
  transparent color**. Original Claire's cyan mesh/red optics
  can already collide with your proposal. Do not treat unknown original
  colors as safe; inspect the actual head/source defaults or mark the choice
  unverified. Hidden hair, covered lips or tiny eyes are not reliable identifiers.
- Make mesh the strongest identity cue. Then contrast the eyes and visible
  accents against the mesh, each other and other heads' assignments. Different
  model shape/name/voice is useful additional identity, never an excuse for
  indistinguishable colors. Do not turn on hair or change a user's presentation
  without permission merely to expose a chosen color.
- Family candidates include strong red `#E6194B`, blue `#4363D8`, green
  `#3CB44B`, orange `#F58231`, purple `#911EB4` and cyan `#00C8D7`. These are
  **examples to evaluate**, not reserved slots, an approved automatic palette
  or a requirement to use them. Check occupancy first; arbitrary RGB choices
  remain available. No fixed sequence is safe for every new session.
- A numerical aid can convert sRGB to a perceptual space such as OKLab/OKLCH
  and maximize the minimum distance to occupied colors. Also reject the same
  hue family even when lightness differs. Raw RGB distance, hex inequality,
  contrast ratio alone or a single unqualified distance threshold does not
  prove distinguishability. Lighting/glow, background, feature size and color
  vision matter. State whether you actually inspected a native preview.
- There is no promise that 40 colored features across eight heads can all be
  unmistakable. If distinct choices cannot be established, do not quietly
  reuse shades or claim success. Report the conflict; ask the user to choose
  a compromise or reduce heads. Never close/recolor other heads yourself.
  An explicit user-requested color wins; explain any resulting collision
  rather than silently replacing that request.

### Inventory, create, recheck: simultaneous-agent reconciliation

Before creating, retain the inventory of existing names/appearances and choose
a five-color proposal against it. Create with all five explicit values; wait
for your head's confirmed appearance, then run `list` again. Recheck after
customization and whenever another head appears or its appearance changes
during an actual interaction. Do not install a polling service or scheduler.

`list` plus `create` is **not an atomic color reservation**. Two agents can
inventory simultaneously and choose the same colors. Do not claim that names,
one initial check or this instruction file prevents that race.

For cooperating agents created concurrently after their inventories, the
lexicographically smaller normalized session name keeps a conflicting choice;
the other agent changes **only its own** colors and verifies again. A head
already present in your pre-create inventory, an explicit user choice or an
unknown owner's head takes precedence over your new proposal. Never assume
you may recolor another chat, or that its owner follows this skill.
Bound reconciliation to three attempts; on continued conflict report it
without announcing a distinct identity. The GUI/ordinary CLI do not enforce
this policy and can change appearances later. This is cooperative checking,
not a lock, reservation database, security boundary or human-vision guarantee.

## 6. Create once, confirm ready, then speak

After selecting your unique name and **checked** colors:

```powershell
# Set these to your own name and inventory-checked RGB choices first.
& $Agent create --session $Name --model $Model `
  --mesh-color $Mesh --eyes-color $Eyes --hair-color $Hair `
  --lips-color $Lips --eyebrows-color $Eyebrows
```

Mouths default to the original opaque surface: no added black cavity or
transparent neutral seam. Only when the user explicitly requests it, append
`--mouth-transparency` to `create` (or an explicitly owned direct `host`).
The manager API equivalent is the creation boolean `mouthTransparency: true`;
false/omitted keeps the default. The native-rim cutout is then permitted only
at least 0.65 cm beyond neutral outer-lip separation, not at every opening.
This is not a live `configure`/settings option, normal head opacity, oral
retopology or anatomical contact correction. Do not silently enable it for
speech or idle yawns, and never recreate an existing head just to apply this
default. Continuous model-aware lip masks follow rest-space coordinates
through motion; their symmetry is not a guarantee of symmetric projection,
extreme-pose fit or owner-accepted anatomy.

`starting` is not ready. Wait with bounded backoff (for example 0.5-2 seconds,
up to 90 seconds), stop on failed/unavailable, and inspect errors rather than
repeatedly creating. During startup, use the protected manager `inspect` route
shown below: it knows about manager-owned starting heads even before their
individual descriptor exists. Direct CLI `status` needs that descriptor and
can fail while a newly created head is still starting. Once present,
`& $Agent status --session $Name` checks the host directly.
Verify `"ready": true` and the confirmed model/appearance;
recheck the color policy before announcing your identity.
Do not expose descriptor contents or the capability URL.

Speech is UTF-8 plain text on **stdin**, not a text command-line argument:

```powershell
$OutputEncoding = [Text.UTF8Encoding]::new($false)
$JobId = [guid]::NewGuid().ToString('N')
'The build is ready.' | & $Agent say --session $Name --speaker $Speaker --id $JobId
```

Keep the request ID before submitting. Safely quote text; never evaluate
speech as a shell command. Use 1-280 characters. There is no spoken-duration
cutoff; Kokoro audio generation has a separate90second watchdog. Summarize
longer answers; no automatic chunker/backlog is provided.
The head is busy while generating/playing/cancelling and rejects overlap.
Serialize your own replies instead of interrupting another request.

`say` waits for the real audio player's `ended` event. Exit 0 means completed,
not just accepted/generated/playing. It is not proof the user heard or liked
it. Failed/cancelled jobs return nonzero. Keep the written answer and report
failed/unavailable narration honestly; do not silently substitute cloud TTS.

## 7. User-directed live changes, profiles and authorised replacement

User-directed customisation may target **any explicitly selected shared head**,
not only a head this chat created. Joining alone does not authorise changing
another participant's look/voice or closing it. Never weaken the native broker
key guard. Check the current manager supports `sharedProfiles` and
`sharedReplacement` in its protected status; on mismatch, report the old runtime
and coordinate an authorised idle-manager upgrade, not a fallback head.

Discover live controls, including visual eligibility, before constructing a
profile. These are CLI commands, not a generic `--settings` flag:

```powershell
& $Agent controls --session $Name
'{"zoom":"0.8"}' | & $Agent settings --session $Name --set
'{"settings":{"presentation":"facemesh","zoom":"0.8","hair":false},"colors":{"mesh":"#EE7733"}}' |
  & $Agent shared-profile --client $Client --set
& $Agent shared-profile --client $Client
```

Replace example values with the user's choices and actual schema. `settings`
changes one live input globally; `configure` changes feature colors globally.
For shared heads both route through the manager's private-key lane and require
an idle broker. Busy is backpressure, not permission to interrupt/retry a
mutation or restart. Save a per-client profile instead for the next FIFO turn.
Profiles accept only eligible visual settings and five feature colors; voice,
audio, pinning and creation-only fields are excluded. Physical voice ownership
does not become per-agent. Checkboxes use booleans; ranges/selects use strings.

`shared-profile --set` replaces this client's RAM-only **sparse patch**.
It does not immediately change the head. Each new speech ID snapshots the
current profile/version; a later profile edit never rewrites pending/current-ID
work. The worker applies confirmed visual changes just before that utterance.
The last-used appearance stays. Omitted fields intentionally remain sticky/
shared, not isolated baselines: include every desired visual field and all five
colors when the user's profile requires them. `{}` clears future overrides,
not current appearance. Leave/manager restart discards the profile.
Creation-time performance mode wins over profile opacity; `profileWarnings`
reports that exception without deleting the preference.

Conditional view/hair/style/framing controls apply in dependency order. Native
confirmation remains authoritative. Partial/lost configuration halts the queue
for inspection; never replay/roll back blindly or announce that nothing changed.

Only when the user explicitly authorises a **creation-only** change:

```powershell
$Operation = [guid]::NewGuid().ToString('N')
& $Agent shared-recreate --client $Client --id $Operation --confirm --model mark
& $Agent shared-status --client $Client
```

`--performance-mode`/`--no-performance-mode` and
`--mouth-transparency`/`--no-mouth-transparency` are also supported.
Retain the operation ID privately before submitting. `--confirm` records
caller-declared user permission, never infer it from joining or a failed
cosmetic edit. The response acknowledges an operation, not completed startup.
Inspect `replacement.state` until `completed`; a lost reply requires inspection,
not resubmission. Only the latest operation ID/fingerprint is retained in RAM.

The broker finishes current speech and pauses its bounded FIFO, proves the
original descriptor/actual owner exit, creates the same logical name with its
key/selected voice, and restores current available controls/colors. Joined
chats, captured profiles and waiting jobs remain in place; no manual rejoin.
There is an unavoidable startup pause, not uninterrupted sound. Queue expiry
excludes that actual barrier; the CLI adds at most150seconds reported pause
to its wait budget. No voice fallback, descriptor deletion, process kill or
unsafe adoption of unknown/live owners. A failed/uncertain replacement halts
for inspection and never replays speech. Current clips, placement and inactive
per-view UI caches are not restored. Ordinary trash/Close remains terminal,
and an unplanned Manager restart still loses RAM state. Only the explicit
full recommission below restores all captured joined membership/profile metadata.

An operator-authorised full Manager/head recommission uses the prepared
Python's `-m verona.recommission --id $Operation --confirm`. This is not
permission granted merely by joining. It checkpoints configuration privately,
requires drained owned heads, fences new work, proves old owners' exit/removal,
restores exact names/model/voice/policies/available controls and qualifies a
fresh fixed-line animated utterance before lifecycle publication. Use the
host's approved persistent process lane; `--stay-with-manager` keeps the
coordinator alive for that Manager's lifetime when required by host process
ownership. Verify the operation's redacted completed output/readiness, not
merely a running launcher. Never print its private checkpoint, which contains
runtime capabilities. A failed/interrupted checkpoint and retained maintenance
latch require inspection; do not rerun or manually remove them.

The single manager GUI discovers sessions and exposes five color pickers/hex
fields, speech controls and each selected model's actual native controls.
Retained unavailable/closed/failed/disconnected records live in a separate
collapsed **Inactive / unavailable** section. Starting heads remain current.
Inspecting a record does not delete/recover/restart it; unknown owners are
never described as confirmed exited. Current and inactive counts are separate.
Its **Universal audio** setting saves one whole Spotify speech-volume
percentage0-100for all native heads, default10%, including current speech.
It is not a per-chat profile or head-panel setting. Other apps/master/mute/
playback remain unchanged; quieter sessions are not raised above their original
level. Live retarget and uncertain restoration preserve the original journal.
Unconfirmed saves require readback, not automatic mutation replay.
**Editable now** contains available live inputs. **Read-only settings**
distinguishes immutable session/model from temporarily unavailable controls;
the latter may unlock in a different mode or after speech.
Never infer that every grey input must be set at creation.

Live CLI appearance changes:

```powershell
& $Agent configure --session $Name --mesh-color $Mesh --eyes-color $Eyes `
  --hair-color $Hair --lips-color $Lips --eyebrows-color $Eyebrows
& $Agent status --session $Name
& $Agent list
```

RGB accepts `#RGB`/`#RRGGBB`; CLI `default` removes an override. The app allows
originals, but agents must reassess collisions before restoring shared
defaults. Color changes are atomic validated patches and do not regenerate
motion/audio. Confirm the returned appearance, not merely your submitted hex.

Every current model shares these five feature controls and the presentation,
neck, hairstyle, gaze, zoom and blinking inputs. Lip/brow masks and native hair
placement remain approximate; a setting existing is not aesthetic acceptance.
Discover each live control rather than guessing its availability.

**Eyebrows and eye glow:** the owner permits agents to choose distinctive
eyebrows for their speech. Prefer a sparse per-client visual profile rather
than racing global settings. `brow-preset` supports `original`, `natural`,
`bold`, `fine-arch`, `angular`, `downturned` and `custom`. Custom fields cover
thickness, length, arch, angle, height, spacing, taper, peak and angularity;
discover their actual bounds first. A numeric edit selects Custom. Profiles
apply a named preset first, then explicit numeric overrides. Omitted values
remain sticky/shared. This permission does not change voice/model ownership.

The Manager's Appearance section includes `eye-glow-strength` ("0".."200",
0 means the unchanged normal eyes) and `eye-glow-opacity` (`follow`/`ignore`).
Ignore preserves visible-eye brightness even at zero head opacity, without
defeating blink/depth occlusion. Physical performance mode still wins with an
explicit warning. Additional glow is authored optics, not calibrated light
output or emotional inference. These are eligible visual profile settings.

Per-utterance CLI flags include `--voice` (exact installed English voice name),
`--expression`, `--intensity` (0..0.6), `--gain` (2 or 4), `--voice-only` and
`--timeout` (optional finite seconds, at least1; no default total deadline).
Neutral/intensity0.35/gain4 are CLI
defaults; omitted `--voice` keeps the head's current voice. Voice-only requires neutral.
Expressions are `neutral`, `surprised`, `angry`, `cheekiness`, `disgust`, `fear`,
`grief`, `happy`, `outofbreath`, `pain`, `sad`. Do not invent emotion combinations.
Expression conditioning changes the face, not the voice's emotion.

**The message and situation define the expression.** Do not select an emotion
just to demonstrate the feature or avoid looking monotone. Plain technical
progress, diagnostics and maintenance summaries normally use `neutral`.
Choose a supported non-neutral expression when the actual words and context
justify it: `happy` for a genuine celebration, `surprised` for genuine surprise,
or `cheekiness` for an actually mischievous/playful remark, not an ordinary
technical update. The owner explicitly rejected cheekiness used merely as a
technical feature demonstration. There is no expression quota, random selector,
forced banter or requirement to exaggerate.

This is deliberate authored presentation, never inference about the user's
feelings or evidence that the agent feels something. Preserve the voice/gain;
normally retain the bounded0.35intensity default. Cheekiness includes the
reversible sideways lip cue when enabled. Kokoro does not implement emotional
prosody, so facial expression does not make the voice emotionally expressive.
Voice-only speech requires neutral. Do not silently regenerate/replay an old
update to add emotion. Existing active
chats must actually load this guidance; editing a skill cannot rewrite their
current instructions or wake them.

For volume, supported rate/bass/treble, orientation/zoom, presentation or pinning,
use `settings --session ... --set`, the GUI or the protected manager API. Kokoro
pitch/emphasis remain unsupported. Discover
the exact current control ID/type/range/options first; change one setting.

```powershell
Set-Location $VeronaRoot
@'
import json
from verona.agent import call, manager_path, read_descriptor
# Replace with the head the user explicitly asked to customise. Never print the descriptor.
name = "USER_SELECTED_HEAD"
manager = read_descriptor(manager_path())
head = call(manager, {"action": "inspect", "session": name})
if not head.get("ready"):
    raise RuntimeError(f"Head is not ready: {head.get('state')}")
print(json.dumps(head["controls"]))
# Example only: after confirming "volume" is enabled and supports this value:
# result = call(manager, {"action": "settings", "session": name,
#                         "settings": {"volume": "0.5"}})
'@ | & $Python -
```

Checkbox settings are booleans; select/range settings use the schema's string
values. Do not force disabled controls or infer their bounds. Check confirmed
metadata and errors after applying. Apply only the user-directed changes.
**Follow cursor (eyes or head)** is the tracking master; choosing **Head follows
cursor** alone does not enable it. New heads default Always on top on; pin
checkbox and session/model name live inside the collapsed **sliders-icon**
controls. This is ordinary Windows topmost behavior,
not precedence over secure desktops/fullscreen or every other topmost app.
Manual close/recreation does not preserve preferences. The authorised shared
replacement restores only current available controls/colors, not hidden-view
caches or desktop placement; profiles themselves remain with the broker.

## 8. Best performance without pretending the face is real-time inference

Optional cursor Easter eggs are off by default. Manager's Universal settings
saves the choice for future head/server startup; restart the head after saving.
Disabled and physical-performance heads do not import the interaction/gesture/
liquid modules, create effect state or watch for policy changes. Saving or
reloading only the renderer does not enable them. Existing idle life is
independent. Keep these secret reactions out of GIFs and showcases.

Current loading contract (vr-57, extended by vr-65/66): FaceMesh is a
presentation, not a second neural identity. The manager does not load a model
or numerical/inference libraries; each warm head loads either Mark's own
network/PCA or Claire's, plus only its selected adapter. Unselected head
assets are not loaded from the catalog. Hidden hair/inactive view
GPU buffers are released. Unlit views keep motion only in the GPU, without
a CPU motion copy or normal slots; switching to lit Claire reads the same
samples back once and can briefly stall. Do not promise zero model memory.
The chapter07 vr-57 audit measures manager private memory near19MiB and head
startup peak near288MiB in its isolated CPU probe; these exclude the full
Electron process tree. Its75.3% reduction is geometry-buffer allocation after
view cycling, not total VRAM or total application RAM. No universal speed,
latency or eight-head guarantee follows. Never restart an existing head just
to apply the optimization; use the next normally requested owned launch.

- Reuse the chosen warm head across replies and explicitly assigned chats;
  reuse its engine and Kokoro speech
  worker. Never cold-start per answer or create several heads for one chat.
  For an explicitly dedicated head, close it when unused. Each extra head costs
  CPU/RAM/Chromium; shared participants leave without closing the pooled head.
- Use short useful sentences, await completion and avoid simultaneous neural
  generation where practical. Do not globally tune thread counts or monopolize
  the CPU; manager-owned children already bound BLAS/OMP threads to two.
- When the user values narration latency over moving lips, explicitly choose
  voice-only: `'A quick update.' | & $Agent say --session $Name --speaker $Speaker --voice-only`.
  It skips neural motion and leaves a static head. Never describe that as
  synchronized animated speech or silently use it when animation is expected.
- Warm latest-only caches can reuse exact-repeat clips/synthesis; an
  expression-only change can reuse speech. Arbitrary new text still needs
  synthesis/inference. Do not keep saying old text just to manufacture a cache
  hit. Stop/cancellation/reload can discard the current clip/sample.
- For graphics pressure, inspect the model's supported controls: lower mesh
  detail, disable unneeded hair/points/edges or cursor following, and avoid
  unnecessary views. Change only with user permission and actual available
  controls. Keep the owner's FaceMesh/bright-spokes/4x preference unless asked
  otherwise; do not degrade it silently for a benchmark.
- Historical pre-vr-57 measurements are examples, not SLAs: six-model cold readiness
  about7.3-12.5seconds; one ready snapshot about738MiB Claire/864MiB MPFB summed
  working set, including shared pages, not peak or unique memory. One warm
  voice-only run acknowledged playing at0.910seconds; total4.212seconds includes
  playback. New animated sentences can take several seconds. The eight-head
  cap is a defensive limit, **not qualified eight-way performance**.
- Read actual `secondsToPlayback`, `secondsTotal`, `clientSeconds` and cache
  fields when returned; distinguish preparation from playback duration.
  Do not call submission time GPU completion, claim locked60fps from one
  sample, or infer listening/phonetic acceptance from successful playback.

## 9. Stop, close, errors and recovery

```powershell
& $Agent stop --session $Name --id $JobId
& $Agent status --session $Name
# Only when this chat no longer needs its head:
& $Agent close --session $Name
```

Cancel only your known request ID. A stop acknowledgement requests cancellation;
it is not proof cleanup has ended. Wait for terminal state. Native playback
pauses after delivery; generation reaches its batch checkpoint; synchronous
Kokoro synthesis must return (generation watchdog90seconds). A busy head remains
busy until terminal acknowledgement. Ctrl+C/timeout in `say` requests
cancellation for that same request; it does not close all heads.

After lost connection, inspect your status before any retry. Reusing the
**current** ID with identical inputs does not replay; changing inputs under
that ID fails. Only the latest job exists. There is no durable exactly-once
history, automatic retry or safe replay of a forgotten/replaced ID.
Never narrate a reply twice merely because the first response was lost.

Closing your head removes its descriptor/disposable profile and speech RAM.
Manager Exit/Ctrl+C closes manager-created heads, including other chats, so
**do not exit a shared manager** just because your chat is done.
Closing its browser tab does not stop it. Unexpected manager death stops its
owned heads; external hosts are independent. Restart is explicit, never a
hidden recovery replay or authority to interrupt another user's runtime.

Descriptors under `%LOCALAPPDATA%\Verona` contain private per-run capabilities.
Do not print, copy, publish or hand-edit them. Stale/unreachable descriptors
are errors, not permission to delete somebody else's files or kill processes
by name. Verify exact owned process identity and follow the checkout's
recovery contract; coordinate any unavoidable interruption. WebGL/audio/
device/voice/asset failures remain explicit. No arbitrary file serving,
automatic cloud fallback, transcript log or device activation.

## 10. Installation, verification and source of truth

This is one self-contained `SKILL.md`, so a compatible agent may read it
directly without installing supporting code. Copilot CLI1.0.114 documents:

```powershell
# Run from a trusted Verona checkout; installs the local file personally:
copilot skill add .github\skills\verona\SKILL.md
# Or add --project to install that file into another project's .github\skills.
```

That CLI materializes a file-source skill at
`~\.copilot\skills\verona\SKILL.md`. Project discovery also supports
`.github\skills\verona\SKILL.md`; other hosts need their own compatible loader.
Inspect an existing installation before replacing it. Verify the installed
content and discovery; do not restart another active session to refresh skills
or claim every already-open host automatically loaded new instructions.
Local installation needs no GitHub credentials. A private-repository checkout
or model asset access is a separate permission/setup concern.

### Use from another Agency session, including an already-open chat

The owner's library copy is:
`C:\devdesk\homedesk\skill-library\skills\verona\SKILL.md`.
It is the complete skill, with no companion references/scripts needed to read
its operating instructions. It is not a portable Verona runtime. The prepared
checkout and its source docs/assets still have to be accessible locally.

1. In the other local Agency chat, paste this request (replace paths if moved):

   > Read `C:\devdesk\homedesk\skill-library\skills\verona\SKILL.md` completely,
   > then use Verona for this chat from `C:\devdesk\homedesk\Verona`. I opt in
   > to concise spoken summaries while keeping written answers. Use the head
   > I explicitly name, with this chat's own client UUID and scoped queue.
   > Preserve an existing head's model, voice, colors and settings.
   > Speak with --speaker set to this chat's actual readable name, never its
   > UUID or the head's name. If unavailable, ask me once for a spoken label.
   > Do not manually prepend it; Verona adds it in the same queued utterance.
   > Do not create a fallback head, interrupt another client, restart the manager or
   > close a shared head; leave membership when finished. If I name no head,
   > use Verona's two-minute manager choice; create immediately if none exist,
   > otherwise create after an unanswered choice. Use a unique one-word proper
   > name for a new head, never a GUID.

2. The agent must actually read the file and verify local command access and
   prepared dependencies. Approve only the required scoped file/process access
   when its host asks. Do not disable sandboxing or broadly grant all paths
   merely to make discovery work.
3. Expect the agent to start/reuse the one manager, retain its client identity,
   explicitly join, check readiness and preserve the head's confirmed choices.
   Session B follows the same instructions with its own client identity and
   the user's selected head. The user need not manually launch Verona first.
4. The manager lists/selects the heads for inspection/customization. Ask the
   owning chat to stop its own narration or leave when finished;
   do not Exit the shared manager while other chats need it.

This explicit-path handoff does not depend on skill autodiscovery. If a
compatible host already discovers the skill, "Use the Verona skill for this
chat" is shorthand, not proof it loaded the correct file. Copilot CLI1.0.114
documents `copilot skill list --json` and interactive `/skills reload`; those
commands are **not verified as Agency commands**. Do not invent an Agency
installation/reload flow or restart another active chat. A remote agent with
no execution access to this Windows machine cannot drive these local heads.

Before an opted-in speech handoff, verify: correct checkout/manager, joined
client identity (or explicitly dedicated ownership), ready head/model,
preserved confirmed choices, own job ID and successful terminal result.
Report color conflicts, unverified preview or failed speech honestly.

The checkout's `book\README.md` index includes the separately frozen
Living-Face Journal v2 with a clickable 150-topic ELI5 appendix. Frozen books
retain their own historical cutoff; use current source/guide for later
behavior. Author-checkout local review HTML/GIFs are not installed head
assets or guaranteed files in a fresh clone. Old raw capture sequences were
intentionally pruned during cleanup; do not restore obsolete runtimes or
download sources merely to reproduce an old receipt.

**Runtime baseline:** reviewed through vr-87/88 at
`3d5bc5fcdc9d96319a8628697d98aba145722847`: opaque-default creation policy,
continuous model-aware lip cosmetics, Rowan's effective gain and attached
Akari lashes. The subsequent vr-92 toon restoration affects the separate
anime review renderer only (commit `25cb953`); vr-93 refreshes public previews.
vr-119 subsequently makes Akari selectable and ports its authored complete-pose
warp, attached details, optics, bob and toon shading to the shared player.
v0.3.1 is an
older release, not evidence that these later source changes shipped in it.
Recheck current checkout behavior
before assuming commands/defaults stayed unchanged. Authoritative mechanisms:
Current vr-99 adds `join --head`, manager-owned timed head choice, recognizable
automatic names and per-head shared-client arbitration. This supersedes older
one-head-per-chat guidance; it does not migrate running hosts automatically.
`verona\agent.py:main`, `SessionManager.create/list/command` in
`verona\manager.py`, `MODELS/COLOR_KEYS/colors_patch` in
`verona\session_config.py`, `manager.js:showControls`, `agent-player.mjs:startAgent`
and `session-controls.mjs:attachSessionControls` under `verona\web`,
`desktop\main.cjs`, `docs\prototype-guide.md` and chapter10 under `docs\chapters`.
Idle behavior and sound are owned by `idle-life.mjs:createIdleClock`,
`idle-sound.mjs:createIdleSound`, `performance-mode.mjs` and the authenticated
routes backed by `verona\idle_audio.py`; chapter11 explains their boundaries.
This instruction file adds no runtime color lock, global narration hook,
model, reservation service, installer, release or deployment.
