# Running the Verona prototype

Verona turns a text sentence into local speech and a synchronized animated face
made of connected points and edges. The Windows prototype works on CPU, with
installed English voices and explicit expression controls. Accurate human
articulation is the goal, **not an established result**. Recording import and a
voiced personal assistant remain future work.

**Milestone 2 / 7 December 2026 / v1.2.1:** [release notes](releases/v1.2.1.md)
describe the current source scope. [Milestone architecture](chapters/12-second-milestone.md)
connects sharing, voice ownership, native windows and resource measurement.
The earlier [v1.1.0](releases/v1.1.0.md) introduced named selection and shared
speech. The immutable
[first public release / v1.0.0](releases/v1.0.0.md) records its historical cutoff.
Its notes identify
the source distribution, current gallery, setup and qualification limits.
The downloadable source ZIP is not a prepared environment or executable installer.
Earlier prototype/engineering releases remain available unchanged.

## Current choices and safe defaults

Seven choices are available: Aster (`claire`), Rowan (`mpfb`), Kestrel (`mark`),
Vale (`reference-structure`), Linden (`reference-shell`), Onyx (`male-sharp`)
and Akari (`akari`). Use IDs with the CLI. Mark owns its actual network/PCA;
the other shapes use Claire motion. Akari now loads the authored anime sculpt
in the shared production player, with attached lashes/brows, teal optics,
violet layered bob and toon shading. It is not Japanese-language speech or
a separately trained neural identity. Supplied-GLB studies are not choices.

New named heads default to **Random head variant** in the Manager. Omit
`--model` or pass `--model random` to `create`, `host` or new-head `join`
for the same uniform choice among all seven IDs. An explicit ID such as
`--model claire` or `--model akari` stays fixed. Each actual creation draws
once; repeats are possible, not a no-repeat rotation or a saved history.
Joining an existing head, refreshing the Manager form, restarting/restoring
an existing logical head and replacement do not reroll its model. Random
does not choose a different voice/color policy or preload every model.
Missing assets and creation failures remain errors, never a reroll/fallback.

All share four presentations and the applicable hair, framing, XYZ, cursor,
blink, brow/color and glow controls. Akari starts shaded with her bob visible;
Mark starts with visible textured curls fade. Other defaults and existing
heads are unchanged. `claire` means Akari layered bob only on Akari and
original Claire waves elsewhere. Spiral curls and swept quiff fade remain
shared options. Retired quiff/side-part IDs fail rather than aliasing a new cut.

**Hair physics** affects **Claire waves and Spiral curls only**: fixed roots,
inertial bending, delayed ends and damped turning response. Both short fades
remain rigid, including their tops and stubble. Akari's original bob retains
the shared legacy `claire` style ID and uses the same long-style field.
It starts enabled without changing hair visibility or hairstyle.
The owner's latest follow-up doubles the current long-style displacement,
retaining its spring timing and damping.
Disable it for static hair. It settles without a permanent animation loop,
resets across hiding/sleep/resource discontinuities and does not simulate
strand collision, wind or contact with the face.
[Measured workload and limitations](chapters/10-desktop-overlay-and-gaze.md#measured-cost-not-a-promise)
are more useful than a universal CPU/RAM estimate.

New automatic names draw uniformly from65.6millionpronounceable coined names.
Current descriptors, live children and retired names are excluded
case-insensitively without maintaining a generated-name history. Old names
stay unchanged; historical uniqueness is probabilistic, not perpetual.

## Performance consumption: read the overview first

Open **Performance consumption** in the Manager. Overall, Manager and each
head show eight graphs together; click or keyboard-activate any chart to open
its expanded live history. Escape/Close returns focus to the same chart.
Open a head card for its still and process-level details.

| Metric | Meaning and important limit |
| --- | --- |
| CPU | Whole-machine-normalized usage, not percent of one core; the first baseline is unavailable. |
| Resident RAM | Summed owned-process working sets; shared physical pages may be counted repeatedly. |
| Private commit | Process-private committed address space, not currently resident RAM. |
| Read/write | Process I/O including pipes/devices, not physical-disk utilization. |
| Threads/handles/processes | Attributed owned-process counts, not a leak diagnosis by themselves. |

Overall deduplicates verified PID/creation identities. Ordinary shared-browser
tabs and GPU/VRAM are excluded. The view requests samples only while open,
shares a two-second backend cache and retains at most60page-memory samples per
group. Missing readings/gaps are visible; there is no invented history before
opening the view. A head still comes from its owned render surface, never
the desktop. Browser close/reload loses this temporary graph history.

## Compact windows and Windows desktops

Managed native bounds preserve face pixels/projection while reducing unused
window space and reserving allowed turns, idle motion, cosmetics and hair sway.
Some empty margin is necessary; the crop is conservative, not the smallest
possible rectangle for every frame.

The collapsed59.5x32glass capsule has a19.5x30dotted native drag target beside
the separate38x30sliders button. Drag dots to move the head; click sliders for
controls. New owned Windows windows default to **Show this window on all
desktops** independently of **Always on top**. Manual unpin is respected and
new controls inherit the parent's state. An unsupported shell interface is
an explicit controls diagnostic, not silent success or automatic retry.

## Compact head controls

The Manager's **Appearance** section also exposes eyebrow presets/custom shape
and **Eye glow, 0-200%**. Zero means normal existing eyes, not no eyes.
**Follow head transparency** fades eyes with the head; **Ignore head
transparency** preserves visible eye brightness while fading the rest, including
at 0% head opacity. Creation-time performance mode still enforces its 10% idle/
100% speech policy and displays that exception. Glow/presets change cosmetics
only, not voice, inference or expression. Original restores the earlier brows;
editing a shape slider selects Custom. Controls and per-chat profiles are RAM
settings, not saved personal baselines. See chapters [09](chapters/09-verona-character-and-waves.md)
and [10](chapters/10-desktop-overlay-and-gaze.md) for mechanisms and constraints.

The small head tab opens custom glass controls: aligned zoom icons, a labelled
100%reset, the half-circle opacity slider, overlapping-window **Always on top**,
**Verona Manager** and a red trash control.
The labelled Manager action opens the already-running manager; pending/failure
is visible and never creates or recovers one. Zoom and pin affect the original
head, not another renderer/audio owner. Escape, blur and dismissal destroy only
the popup; trash closes that head for every joined chat, not just this panel.
The top-right X dismisses only controls; the dotted header strip moves the
head and panel together. The window icon is blue while on and
muted while off; tooltips, accessible names and pressed state retain meaning.

The popup uses authored translucent layers, reflections and inset highlights,
not native acrylic or a material-status label. The compact header contains
only the head name and model, without repeated Verona branding. Material-inspired
duotone vectors share one grid; hover/keyboard focus raises a decorative glass
lens without moving hit targets or enlarging the window. The opacity slider
keeps its native range behavior under an authored glass thumb/filled track;
keyboard focus survives confirmed changes. Content determines height up to the monitor
boundary; small screens scroll. Reduced transparency and forced colors have
solid/high-contrast treatments. CSS cannot blur unrelated desktop windows;
no desktop image is captured to imitate that effect.
[Research and limits](research/custom-glass-controls.md).

Manager verifies the existing endpoint and asks the browser to open it. This
confirmation does not prove which browser tab became visible. A timeout or
unexpected launcher response is uncertain: inspect your browser and run
`VeronaAgent.cmd doctor`, never automatically replay or start another manager.
Existing native heads keep their loaded host until an explicitly coordinated
restart; source/skill updates do not refresh their running processes.

## Listen to every installed voice

Use the prepared CPU Python and a **new private directory**:

```powershell
.\.local\cpu-env\Scripts\python.exe -m verona.voice_report --output .local\reports\my-new-voice-room
```

Open the printed absolute `index.html` path with its WAVs beside it. Nothing
autoplays; starting another voice pauses the previous one, and Stop resets all.
New reports contain only the installed28Kokoro styles, including their upstream
female/male labels, with the same fixed synthetic line and neutral settings.
The earlier31-sample Windows/Kokoro report remains historical. This is not a
history of every voice selected in chats.

Export uses one isolated worker, synthesizing serially with one lazy Kokoro
model. It does not change head settings, but still consumes CPU/RAM: coordinate
with active use rather than assuming a separate process avoids contention.
Failed voices remain visibly failed; the command exits unsuccessfully and
never substitutes another voice. Existing output directories are not replaced.
This explicit fixed-line export is separate from RAM-only runtime speech; it
does not authorize saving conversations, recordings or private transcripts.
Decoded-media and muted browser checks are not independent listening acceptance.

## Operator maintenance and removed heads

Closing a head disconnects its clients; it does not push a message into idle
Agency conversations. On the next command they see lost membership/closure.
Do not silently rejoin, create another head or replay speech after an
operator removal. A fresh request from the user is required.

For an authorized repair, `python -m verona.maintenance begin --owner <operation-uuid-without-hyphens>`
creates an exclusive owner-held latch. Use the prepared CPU Python.
Then explicitly close the affected manager/heads and verify their actual
processes exit; the latch itself does not terminate running processes.
Normal launchers/startup, manager admissions and agent speech/configuration
reject maintenance. Diagnostics and scoped cleanup remain available when the
endpoint exists. Missing endpoints still report failure, not an empty inventory.

While holding that same operation's latch, `retire-head --head <name> --owner <owner>`
records an already-removed name persistently. Normal named creation/join reject
it, and automatic naming excludes it. The manager inventory's `retiredHeads`
reports these names. An explicit `restore-head` with the same arguments removes
the tombstone but starts nothing. These are subcommands of
`python -m verona.maintenance`, not `VeronaAgent.cmd`.
After repairs, `end --owner <owner>` releases only that operation's latch.
Restart the manager explicitly; do not resurrect removed heads or old jobs.

The latch and retired names live under `%LOCALAPPDATA%\Verona`, independently of
manager restart. They are cooperative same-user state, not protection against
hostile code. A crash does not automatically clear maintenance. A foreign,
changed or malformed record needs explicit operator review, never automatic
deletion. Old already-loaded binaries do not gain new guards through a skill
update. Generation failures now expose a bounded stage/code and safe known
worker diagnostics; arbitrary exception payloads are not echoed or logged.
No automatic retry is added.

## Run the prototype

This checkout is already prepared:

```powershell
.\Verona.cmd
```

This is the **one manager GUI**, also opened by `VeronaDesktop.cmd`. Create a
named head, choose any of seven models and set its five optional colors.
Selecting its session shows confirmed colors and its actual native controls:
voice, expression, volume and the view/orientation options that model supports.
Use **Speak**, **Stop this speech** and **Close this head** centrally.
The session rail keeps head selection separate from the speech workspace.
Expand **Appearance** for the five colors; **Manager options** contains Exit.
Unsent text, voice-only and raw color edits stay with their selected head while
this page stays open. Reload discards these drafts. A failed connection is
explicitly stale, not a fresh empty list; use Refresh to recover.
The head windows show the face and session identity, not separate settings GUIs.
Models are selected at creation; close/recreate a session to change its model.
Mouths use the original opaque surface by default, without an added black
cavity. Check **Mouth transparency** when creating a head only if you want
wide openings to reveal the desktop. Near-closed lips still stay opaque.
This policy is read-only afterwards; recreate the head to change it.
The CLI equivalent is `create --mouth-transparency` (also supported by direct
`host`); omit it for the default. It is independent of head/window opacity.
Changes, speech and colors are RAM-only. A head may take seconds to prepare;
wait for ready, rather than repeatedly creating it.

### Choose an individual or shared head

Each opted-in agent uses its actual chat UUID without hyphens as a private
client identifier; head names are separate, recognizable one-word proper names.
For example, replace the placeholder with your own host UUID:

```powershell
.\VeronaAgent.cmd join --client <your-client-uuid>
# When the user explicitly names an existing head:
.\VeronaAgent.cmd join --client <your-client-uuid> --head Arlo
$Job = [guid]::NewGuid().ToString('N')
'A local update.' | .\VeronaAgent.cmd shared-say --client <your-client-uuid> --speaker "WorkDesk" --id $Job
.\VeronaAgent.cmd shared-status --client <your-client-uuid> --id $Job
.\VeronaAgent.cmd shared-stop --client <your-client-uuid> --id $Job
.\VeronaAgent.cmd leave --client <your-client-uuid>
```

### User-directed live changes and per-chat profiles (vr-107)

Inspect the actual head schema before changing it:

```powershell
.\VeronaAgent.cmd controls --session Arlo
'{"zoom":"0.8"}' | .\VeronaAgent.cmd settings --session Arlo --set
```

Replace Arlo with the selected head. The existing `configure --FEATURE-color`
command also works on shared heads: it now routes through the keyed manager
instead of being rejected by the native shared guard. These operator changes
affect everyone and require an idle broker; busy returns explicit backpressure,
not an interrupted utterance or an unconfirmed deferred change.

For a chat's own visual flavour, save a bounded JSON patch instead:

```powershell
'{"colors":{"mesh":"#EE7733","eyes":"#66DDFF"},"settings":{"presentation":"facemesh","hair":false,"zoom":"0.8"}}' |
  .\VeronaAgent.cmd shared-profile --client <your-client-uuid> --set
.\VeronaAgent.cmd shared-profile --client <your-client-uuid>
```

The client must already be joined. `controls` marks eligible visual inputs
with `profile:true` and reports actual types/ranges/steps/options. Checkboxes
use JSON booleans; ranges/selects use strings. Voice/audio/pinning and
creation-only settings are not cosmetic profile fields. Physical-head voice
ownership remains shared and exclusive. The creation-time performance policy
overrides a saved normal-opacity preference, with an explicit `profileWarnings`
entry; the preference is retained, not silently deleted.

A saved profile replaces that client's prior patch, not the current face.
Each **new** speech request captures its immutable profile/version; saving a
new profile cannot rewrite a queued request or an identical current-ID result.
At its FIFO turn, confirmed visual changes run before native speech in the
same exclusive lane. Nothing resets afterwards, so the last-used appearance
stays. Patches are deliberately sparse: omitted fields remain sticky/shared,
not automatically restored to a private baseline. Include all fields that
must distinguish your profile, including all five colors where appropriate.
An empty patch removes future overrides without resetting the current face.
Profiles are RAM-only, at most one per joined client plus bounded queued
snapshots; leave or manager restart discards them.

Validation uses the actual schema; conditional controls are applied in
dependency order (view, hair/style, framing/neck). Native confirmation loss or
partial application is inspectable uncertainty: halt the queue, do not roll
back/replay mutations or claim that no appearance changed.

### Explicitly authorised creation-only replacement

Only after the user permits recreation, retain an operation ID and request:

```powershell
$Operation = [guid]::NewGuid().ToString('N')
.\VeronaAgent.cmd shared-recreate --client <your-client-uuid> --id $Operation --confirm --model mark
.\VeronaAgent.cmd shared-status --client <your-client-uuid>
```

`--performance-mode`/`--no-performance-mode` and
`--mouth-transparency`/`--no-mouth-transparency` are the other creation choices.
The confirmation flag records caller-declared permission; it cannot prove an
external conversation's authority. Joining, cosmetic edits, a failed request
or an old skill do not supply that permission.

The command acknowledges an asynchronous operation, not completed startup.
Inspect `replacement.state` until `completed`; a lost response means inspection,
never automatic close/create replay. Only the latest operation/fingerprint is
retained, not durable exactly-once history. Identical current operation IDs
return the same state; different options under that ID fail.

The broker finishes current speech, holds waiting jobs, then closes the
cooperating original host. Both unchanged descriptor identity and actual owner
exit/removal must be proved before creating the same logical name with its
key and selected voice. Unknown/live owners and failed voice reservation block
replacement; there is no process kill, stale-file deletion or fallback voice.
Current available controls/colors are restored before queued work resumes;
memberships and queued profile snapshots survive without rejoining. There is
an unavoidable startup pause, not uninterrupted sound. Queue expiry excludes
the actual barrier; the CLI adds at most150seconds of reported replacement
pause to its wait budget. Other backpressure/cancellation bounds remain.

Playback clips, desktop placement and inactive per-view UI caches are not
restored. A failed/uncertain replacement halts pending work for inspection;
no utterance is replayed. Manual trash/Close remains a terminal operator close,
not a request to recreate. Manager restart still loses RAM membership/queue/
profiles; this operation does not turn it into durable recovery.

### Shared speech attribution and limits

Replace `WorkDesk` with the sending chat's actual readable name. Both agent
speech commands require `--speaker`; the CLI adds `From WorkDesk. ` and the
stdin update as one utterance/queue item, not two interleavable requests.
This is explicit caller-provided attribution, not automatic Agency-title
discovery or authenticated identity. If the real name is unavailable, ask once
for an approved spoken label; never substitute a client UUID/head/model name.
Names must be printable single-line1-60character labels containing a letter;
UUIDs (including embedded ones) are rejected. The complete prefix plus update
must fit280characters; shorten the update, not split/truncate it.
Renaming affects new jobs only. Retain the old inputs for an uncertain current
ID; a changed speaker is changed input and must not be used to replay a job.
No manager/head restart or native protocol change is needed. GUI/operator API
speech stays unmodified; raw API callers do not gain verified Agency identity.

Without `--head`, empty inventory creates immediately; otherwise `join` opens
the manager's choice panel and waits120seconds. Select an existing head or
New head. The requesting CLI creates a new head after an unanswered deadline,
using an unoccupied, non-retired proper name (Arlo, Cleo...). `--new` explicitly
requests a separate head. `--no-open` leaves selection in an already-open GUI.
Ctrl+C cancels the pending choice/fallback. If the requesting process dies,
it cannot run the timeout creation; a later explicit same-client join resumes
the pending choice. Lost transport is reported, not automatically retried.

Creation flags apply to a new head only; existing heads keep their model,
voice, colors and policies. Selecting a formerly individual head explicitly
enables broker ownership only when native ready/idle confirmation succeeds.
Old incompatible hosts, busy heads and another broker's ownership are explicit
errors, never permission to restart them. Existing heads are not auto-migrated.
Membership is not readiness: inspect the returned session until ready.

Each selected head retains at most32clients, eight waiting utterances and one
active utterance, with one outstanding request/latest result per client.
FIFO/backpressure is per head; independent heads can still run concurrently.
Queue/readiness expires at180seconds; active speech has no elapsed-time cutoff.
Explicit cancellation has up to100seconds cleanup grace. The CLI has no default
total wait deadline; an explicitly supplied `--timeout` still requests cancellation.
`shared-say` exits successfully only after native playback ends, not admission.
Cancel/leave affect only the caller's request. Leave never closes a head,
including the last client; operator Close requires confirmation for shared
heads. Generic GUI Speak/Stop are disabled there; settings affect all clients.

Text/jobs/results stay in RAM; private per-client credentials live under
`%LOCALAPPDATA%\Verona\clients`. Never expose those files or capabilities.
Only the current ID is deduplicated; forgotten/replaced IDs are unsafe to
resubmit. Uncertain dispatched outcomes halt that head's queue. Inspect before
recovery; no speech replay, automatic fallback or guaranteed exactly-once history.
Restart loses membership/queue/results. Graceful manager exit attempts to release an
idle external host's broker guard but does not close it; failed cleanup is reported.
An unexpected manager loss or unconfirmed external cleanup
may leave that external host guarded, requiring coordinated owner recovery.
Sharing avoids duplicate model/voice/window resources, not each new sentence's
CPU work. No whole-app resource-saving percentage is qualified.

Legacy independent heads can still be created explicitly through the GUI, or:

```powershell
.\VeronaAgent.cmd create --session coding --model claire --hair-color "#442211"
.\VeronaAgent.cmd create --session review --model mpfb --lips-color "#BB4466"
.\VeronaAgent.cmd status --session coding
'A local update.' | .\VeronaAgent.cmd say --session coding --speaker "WorkDesk"
.\VeronaAgent.cmd configure --session coding --eyebrows-color "#776655"
```

`--mesh-color`, `--eyes-color`, `--hair-color`, `--lips-color` and
`--eyebrows-color` accept RGB hex; `default` restores an original feature.
The model IDs are `claire`, `mpfb`, `mark`, `reference-structure`,
`reference-shell`, `male-sharp` and `akari`. Male-SharpJawline is the preserved
owner-named sculpt, not a new accepted Female model. Akari adds the authored
anime sculpt, teal optics, attached lashes/brows and violet layered bob over
Claire's existing neural model. Choose **Akari / anime Claire** in New session,
or use `create --model akari`. New Akari starts in shaded Surface with hair on;
the original hairstyle's legacy ID `claire` means Akari's bob on this model.
The other three hairstyle choices and four presentations remain available.
This adds neither Japanese speech support nor another downloaded model.
Different physical heads share no speech jobs/audio clocks or mutable caches.
CPU/RAM costs grow per head; the safety cap of eight is not an eight-head
performance qualification. Close unused heads. **Exit** closes its owned
heads only; independent `host` sessions remain until explicitly closed.
Closing the browser tab leaves the manager running. Ctrl+C its console also
requests owned cleanup. A managed head watches its original manager's process
handle and closes if that manager exits unexpectedly.

### When another chat cannot reach Verona

Inventory is read-only and never starts a manager or retries speech:

```powershell
& 'C:\devdesk\homedesk\Verona\VeronaAgent.cmd' list
& 'C:\devdesk\homedesk\Verona\VeronaAgent.cmd' doctor
```

`doctor` probes only authenticated manager status with a two-second socket
timeout. Its JSON distinguishes `descriptor-absent`, `descriptor-invalid`,
`descriptor-unreadable`, `connection-refused`, `connect-timeout`,
`response-timeout`, `connection-lost` and `authentication-rejected`. A timeout
alone does **not** prove a stale descriptor. `descriptorProcess: "exited"`
means the recorded process is gone; `running-or-reused` is deliberately not
proof that the current process owns Verona. Unknown process access blocks
recovery. An unhealthy diagnosis exits 1, not a success-shaped empty inventory.
No token, capability URL or speech is included in these client diagnostics.

After the user has asked to open Verona, explicitly launch `Verona.cmd`.
Startup reuses a ready manager; if its recorded owner has exited **and**
the connection fails before a request can be sent, it recovers that abandoned
manager descriptor and starts normally. This fixes the post-crash leftover
that previously blocked every later launch. It does not kill a process,
change any head descriptor, replay a clip or rebuild a user's environment.

For explicitly authorized recovery without starting anything:

```powershell
& 'C:\devdesk\homedesk\Verona\VeronaAgent.cmd' recover-manager
```

Recovery serializes competing recoveries with an OS-released byte lock,
rechecks the descriptor and recorded PID before removal, and refuses live,
reused or unknown PIDs, malformed descriptors and endpoints that respond.
It retains the small `manager-recovery.lock` file; a crash releases the OS
lock, so that file is not a stale-manager signal. Simultaneous new startups
still use exclusive descriptor creation: only one can publish the manager.
If any check fails, retain the descriptor and investigate ownership instead
of hand-editing/deleting capabilities or killing processes by name.

An exited external head remains visibly **unavailable** in inventory; recovery
does not delete it or claim ownership. New heads do not reserve voices for
such a descriptor only when its recorded PID has exited and its status
connection fails before sending. Live/unknown owners and post-connect errors
still block uncertain voice reservation, rather than silently stealing a voice.
The manager logs that exclusion and includes `exitedSessions`
in the create acknowledgement. Reusing the old head's name still requires
owner-coordinated cleanup; a new name never takes over that descriptor.

`list`, `create`, `status` and `say` do not run recovery. Following a lost
speech connection, inspect the owned head/request before any explicit retry;
a post-connect failure cannot establish whether the action started.
Manager recovery does not claim that external heads, voices, animation or
rendering have been tested. Application crashes, PID reuse and permission or
network failures remain possible; unsafe recovery is intentionally refused.

### Idle performance and head opacity

In **New session**, optionally check **Performance-only head** before creating.
It is unchecked by default; ordinary heads have no performance switch and keep
their normal idle movement. CLI `create` and independent `host` accept
`--performance-mode` for the same explicit opt-in. This choice is immutable:
create a new head to change it, not a live settings update. While
silent, it is 10% opaque and suspends cursor tracking, blinking, idle gestures
and their automatic redraws. Face or voice playback restores 100%; pause,
completion or cancellation sleeps again. Generating a line does not wake
the head before playback. Existing blink/follow/idle choices are preserved.

The tiny floating tab offers **Normal opacity**, also available in the manager
as `head-opacity`. This normal 0-100% setting applies to normal heads;
performance-only heads override it with 10% idle / 100% speaking. Their tab
shows a read-only Performance head badge, not a toggle.
Only the head canvas fades, so its controls remain accessible even at 0%.
Settings are RAM-only. The model/clip remain warm; close an unused head to
release its full process memory. [Details](chapters/11-autonomous-idle-life.md#let-a-silent-head-sleep-vr-73).

### Kokoro-only 28-voice offline pack

The prepared checkout exposes28Kokoro English styles:15female-labelled and
13male-labelled by the upstream pack, independent of the face model.
Microsoft speech is archived, not selectable or an automatic fallback.
Explicit setup, from this checkout, using its existing CPU environment:

```powershell
.\.local\cpu-env\Scripts\python.exe -m pip install -r requirements-local-voices.txt
.\.local\cpu-env\Scripts\python.exe scripts\fetch_local_voices.py
.\.local\cpu-env\Scripts\python.exe scripts\fetch_local_voices.py --verify
```

Setup fetches about 115 MiB of pinned model/style files into
`.local\models\kokoro-v1.0`. Runtime never installs packages, downloads assets
or sends speech text to a service. Restart an owned head normally to refresh
its voice catalog; do not interrupt somebody else's session. Missing setup
fails explicitly with setup guidance; runtime never substitutes Windows speech.

New heads reserve unused Kokoro voices. OS-held per-style locks also reject
collisions from direct hosts, live settings and speech overrides; this is not
just a manager inventory preference. Shared chats on the same head intentionally
share its voice. Cards show the current voice. Select
**Voice** in that head's controls, or request an unused startup voice:

```powershell
.\VeronaAgent.cmd create --session review --model mark --voice "Kokoro Michael"
```

The CLI's omitted `say --voice` respects the current native selection. All 28
styles use one lazy CPU model per local-speaking head, not one model per voice.
One child is reused between styles and released on host close. Several warm
neural-speaking heads still multiply memory costs; these voices are not instant.

A voice change pauses/discards the old clip and preview before reserving the
new style; occupied choices fail and leave the selected voice unchanged.
Native controls wait for server confirmation, not just a changed dropdown.
After a lost response the page inspects the authoritative selection; failed
inspection blocks speech until inspected/reloaded, never retries the mutation.
Overrides and cached playback reserve their styles too. A head can retain
selection plus one clip and preview voice (one additional pending style while
generating); replacing/clearing those releases unreferenced styles. Failed
generation releases its pending reservation, not the selected voice.
Normal close/process exit releases OS locks; retained lock files are normal
and must not be deleted to bypass occupancy. All cooperating updated heads
under the same Windows account use the same local registry. This is not a
security boundary against other code or independently exported audio.

An incompatible live head or uncertain descriptor owner blocks unsafe
adoption. Coordinate explicit upgrade/close; never restart another chat.
Already-running managers/heads do not acquire imported Python changes merely
because source or the skill was updated. Older releases keep their old policy.

Kokoro supports speed, bass and treble; unsupported pitch/emphasis visibly
reset to 0/none and become unavailable. API attempts to use them fail, rather
than pretending to apply them. Facial expression controls remain separate from
vocal emotion. Requests remain bounded to280characters, with no spoken-duration
cutoff and a separate90second audio-generation watchdog. Stop discards cancelled output but cannot
instantly interrupt synchronous inference. Failures never substitute a voice.
[Research, exact pins, rights and measurements](research/local-voices.md).

### What a head actually loads

FaceMesh is a presentation of the selected head, not another trained model.
Mark selects its own network/PCA before loading; all other choices use Claire's
network, with only their selected adapter. A Claire head does not load Mark.
Only the selected reference/MPFB adapter loads when that variant needs it.
The empty manager now avoids numerical/inference libraries entirely.
Each warm head still owns one substantial CPU engine and one Chromium shell.

Inactive view geometry and hidden hair GPU buffers are released. Unlit views
keep current motion in the GPU without a second JavaScript motion array or
animated-normal slots; switching to lit Claire recovers those same samples
once, with a possible GPU readback pause, and switching back releases them.
Controls/audio/motion quality remain unchanged. The source payload and current
GPU clip remain needed; choosing FaceMesh does not remove all model memory.

[The measured audit](chapters/07-hazel-claire-and-performance.md#selected-head-resource-ownership-vr-57)
separates startup peak, manager private memory, GPU geometry and remaining
costs. Reuse a warm head, keep sentences short and close unused **owned** heads;
voice-only skips inference but is not moving-lip speech. Source updates do not
restart existing windows; apply them on the next normally requested launch.

### Autonomous idle life

Every model and face type supports **Idle life**, enabled unless reduced motion
is requested. Verona itself chooses thirty face/head actions after
12-28 quiet seconds, avoiding its last four choices. No chat prompts, extra
models or neural inference are involved. Speech, generation, seeking and
direct interaction interrupt the gestures. A paused unfinished manual clip
blocks them so that inspection stays still; completed/cancelled agent output
returns to neutral while keeping its clip available.

Use the selected head's **Idle life** checkbox in the manager. Standalone
players also have **Preview idle action** and **Clear speech**; clearing
discards the current speech/preview and restores idle eligibility. Natural
blinking is independent. Hidden pages cancel work; resuming waits anew.
Five new eye actions include scans, an upward arc, unilateral/alternating winks
and reading glances. Ten further composites combine at least three facial
movements. Looking around moves eyes in both cursor modes without changing
your tracking preference.

**Yawn and sneeze sounds** and **Idle sound level** are independent manager
controls, initially on/**20%, with a hard20% maximum**. Both effects use explicitly
prepared local recordings matched to the selected voice's male/female style;
unknown styles fall back to the head's documented presentation. There is no
synthesized fallback. Automatic yawn audio has a10%chance and a minimum ten-minute gap;
most yawns stay silent, while an explicit preview bypasses rarity.
The yawn opens the lower jaw and separates lips around a transparent cutout,
without teeth/tongue anatomy. Mute or set0% to retain silent gestures;
speech and interaction stop both motion and sound. Visual yawn's choice
weight is 3x each other eligible action, still subject to recent-repeat exclusion.
Native managed heads allow playback; browser autoplay may require opening
**Controls > Enable / retry idle sound**. Failures are visible, never cloud
fallbacks. Waiting and performance-only sleep do not start a sound.
[Catalog, research, mechanisms and qualification](chapters/11-autonomous-idle-life.md).

Supplied yawn/sneeze recordings are ignored local assets, **not shipped or downloaded**.
After desktop setup, explicitly prepare your own permitted source files:

```powershell
.\desktop\node_modules\electron\dist\electron.exe .\scripts\prepare-idle-yawns.cjs "--male=C:\audio\male.mp3" "--female=C:\audio\female.mp3" "--output=C:\devdesk\homedesk\Verona\.local\idle-sounds"
.\desktop\node_modules\electron\dist\electron.exe .\scripts\prepare-idle-yawns.cjs --kind=sneeze "--male=C:\audio\male-sneeze.mp3" "--female=C:\audio\female-sneeze.mp3" "--output=C:\devdesk\homedesk\Verona\.local\prepared-sneezes"
```

Choose a new output directory; existing output is never overwritten. The local
decoder trims near-silence, keeps at most4.2seconds for yawn or2.7for sneeze,
fades25ms boundaries and
never boosts a quiet input. Original files remain unchanged. Its private receipt
records trim positions/hashes; its decoder profile is confined to that output.
After the second command finishes, copy only `sneeze-male.wav` and
`sneeze-female.wav` from `.local\prepared-sneezes` into `.local\idle-sounds`,
without replacing the existing yawn files. Inspect before copying and stop if
either destination sneeze file already exists; do not overwrite local edits.
For another checkout, use that checkout's `.local\idle-sounds` output location.
Missing/invalid effects show an explicit audio error while motion remains
available. Obtain redistribution rights separately; do not commit recordings.

### Natural blinking and current model previews

All seven head choices support **Natural blinking** at rest and during speech.
It is a live checkbox in the manager's actual controls and in each standalone
page. Reduced-motion preference defaults it off; an explicit choice wins for
that page. Hiding the page/loss of the renderer cancels its bounded timer;
resuming waits anew. It adds no neural inference and shares the existing
animation loop. This is procedural cosmetic eyelid motion, not accepted
anatomy or guaranteed visible phases under a severely stalled renderer.

The README gives the original six heads silent emotion/view demonstrations;
Akari's GIF remains the historical authored study. Every head supports **Surface, FaceMesh, FaceDot and
UniformPolygons** over its own geometry. Surface offers transparent polygons or
shaded color/makeup; the internal legacy view ID is still `claire`.
Native MPFB and actual Mark now share neck cut/depth, full-head framing,
XYZ/cursor motion, zoom, colors, four procedural hairstyle choices and blinks.
Hair and makeup are approximate shared decorations, not native hair assets.
[Chapter09](chapters/09-verona-character-and-waves.md)
explains captures, exact source-sample decoding and limitations.

**Exaggeration and cheekiness:** native MPFB fits conditioned and same-audio
neutral motion into bounded faceunits separately, then applies the shared 2x/4x
setting at half strength for Rowan (effective 1x/2x) to their native geometric
difference. Other heads keep their existing gain. Final exaggerated geometry is not constrained to
the native 0..1 rig envelope and is not contact-corrected. Mark uses its own
neural conditioning. **Sideways cheekiness** and its strength slider add a
procedural asymmetric lip pull only during cheekiness clips, with no extra
inference or geometry upload. Disable it or set strength zero for model-only
motion. Stopping resets the cue. Single emotions are explicit, not detected
feelings, combinations or human-accepted articulation.

The transparent purple-haired, pink-lipped cyan head appears in the manager,
source-launched Electron windows and all browser favicons. The README pairs a
larger head with the Audiowide Verona wordmark; both light/dark versions are
pre-rendered, without external fonts. [Branding sources and rebuild](branding/README.md).
Existing loaded windows can retain their old icons and need a
deliberate restart to pick up source changes. The downloaded Electron
executable and existing shell shortcuts are not rewritten.

### Preserved standalone studies and reports

The manager selects all variants; the following legacy study commands are
optional compatibility/research routes, not required for normal use.

**Actual imported MPFB head with speech:** `.\VeronaMpfb.cmd` now starts the
same shared player in a separate capability-protected browser session.
Generate your sentence, then press Play. Its 51 native faceunits are fitted
before neutral-relative geometric exaggeration (effective 1x/2x for Rowan), as described above.
Stop resets the head; keep the console open and use
Ctrl+C to cancel/stop it and clear speech RAM. Closing the tab alone does not
stop the console. Reload after WebGL loss or an expired session.
The historical bounded-fit GIF/sound report is
`.local\qualification\mpfb-speaking-06\review.html`: real speaking clips for
all ten emotions plus neutral, not the old authored-pose loops.
That older report measured native fitting0.66-0.81seconds per83-frame greeting, total
generation3.91-7.38seconds; binding5.08seconds is not full startup time.
Earlier variants and their reports are preserved. The manager now selects
the native head directly; Claire-family named heads start4x/bright-spokes.

**Optional reference-shaped Claire study:** `.\VeronaReference.cmd` starts a
separate, clearly labelled experimental desktop with Claire speech, **4x**
emotions, FaceMesh and bright spokes. Generate a sentence, then Play. It requires
this checkout's pinned local MPFB study asset; it does not download one. This is
an approximate structural fit over Claire, not the separate MPFB native rig,
an accepted Female mode or a change to the normal app. Close it or Ctrl+C its
terminal to stop its owned server and discard speech.

The current local comparison/sound report is
`.local\qualification\claire-structure-07\review.html`: Play the first video
to hear it, compare the shape-only blink, or expand the individual emotion
GIF/video sections. The new whole-head/actual-surface map measured 0.98-1.15
seconds for the 83-frame greeting; full generation measured 4.43-7.51 seconds
across these states, not instant narration. No geometry fit runs during playback.
The owner rejected the older subtle fit as visually indistinguishable; its
report remains at `.local\qualification\claire-reference-04\review.html`.
`.\VeronaReference.cmd --fit shell` explicitly selects that historical map;
the default, or `--fit structure`, selects the new review candidate.

In the desktop app, generate and play a sentence, then click **Pop out transparent
head**. The same head becomes a transparent, initially always-on-top window;
speech continues without reloading. A compact59.5x32collapsed glass capsule sits
centered above the head. Drag its subtle left ridge for native placement;
click the sliders icon for zoom, opacity, Always on top and manager access.
The expanded panel's dotted header also moves the head and panel together.
Its X dismisses controls; red trash closes the head for every joined chat.
Escape or clicking elsewhere collapses it; every pop-out starts collapsed.
The translucent glass styling blurs Verona content, not other desktop apps.
The overlay reserves a little framing room above the crown for this tab.
**Controls** restores the full interface. Close exits
the desktop app and its Python server. Keep its terminal open; Ctrl+C also stops
the owned desktop. No startup service is installed.

**Follow cursor** starts enabled on desktop and follows outside the window
without recording input. In the manager this master is labelled **Follow cursor
(eyes or head)**. Selecting a mode does not turn the master on.
**Cursor mode** chooses **Eyes follow cursor** (default)
or **Head follows cursor (eyes centered)**. The latter turns the entire model
around its eye midpoint while cursor iris masks stay centered. Deliberate idle
eye gestures can temporarily move those irises in either mode. Head aiming is smoothed
and bounded, not calibrated physical gaze; manual X/Y/Z remain offsets.
Disable following to settle back to the manual pose/neutral irises. In the
browser, leaving the page also settles tracking. Mode changes clear old tracking
offsets; reload restores eyes mode and unsaved controls. X/Y/Z sliders
each cover -180 to +180 degrees; **Reset orientation** zeros them and resets
Zoom, not speech. Zoom covers 35-230%; the floating buttons and Controls share
the same value. Large zoom/manual rotations can intentionally clip the model.
Head mode reserves a fixed 20% framing margin for tracked turns, even while
tracking is disabled; returning to eyes mode restores original fitting.
Moved overlay placement survives Controls/pop-out in RAM, clamped to an
available monitor's work area on return. Restart restores initial placement.
**Overlay always on top** can be disabled. Transparent regions may intercept
clicks: this version does not provide click-through or manual window resizing.
Pinning uses a qualified above-taskbar Windows level; disable it for normal stacking.
See [desktop mechanisms and limits](chapters/10-desktop-overlay-and-gaze.md).

**Framing: Head and neck** cuts off the shoulders below the throat in desktop,
overlay and browser. **Full bust** restores the original extent and remains the
default. Choose framing in Controls before popping out. Switching is immediate
and preserves speech, voice, gaze, orientation, zoom and material; Reset
orientation leaves it alone, while reload/restart restores Full bust.
It submits fewer skin/hair polygons and calculates fewer animated normals.
Speech-generation cost and full motion storage are unchanged. This is an open
presentation cut, not a newly modeled closed neck or full-body asset.

The previous browser version remains available, without the desktop dependency:

```powershell
.\.local\cpu-env\Scripts\python.exe -m verona --open
```

Keep its terminal open. In the browser, type a sentence, click **Generate face**,
then **Play**. Try the greeting, P/B/M, F/V and vowel example buttons.
Hazel is the default when installed; David and Zira remain selectable. The head
uses **Verona's original rest styling over Claire motion**, with optional
side-parted espresso waves. The trained model remains Claire, not a new identity.
Open **Edit voice** for pitch, speed, warmth/bass, brightness/treble and emphasis;
**Reset voice** restores Hazel/default settings. **Preview voice** prepares a
voice-only sample: press its audio Play control to hear it without generating
face motion. Generate face applies those settings to both speech and animation.
Pitch is a Windows-engine request, not a calibrated acoustic semitone shift.
Neutral plus Happy, Sad, Surprised, Angry, Cheekiness, Disgust, Fear, Grief,
Out of breath and Pain are separate explicit inputs, not inferred from text.
Happy maps to model joy, Sad to sadness, Surprised to amazement and Angry to
anger; the remaining names match their model channels. All ten use bounded0-0.6 strength.
Out of breath changes facial conditioning, not the voice or synthesized breaths.
Only one emotion is selectable; mixed-expression inputs are not supported.
**Emotion exaggeration** selects **2x** (unchanged default) or **4x** the
same-audio neutral-relative difference, not all speech motion.4x is100% more
than the previous2x. Neutral and zero strength stay unchanged at either setting.
Uncached non-neutral clips need an additional local inference pass; exact
repeats can still reuse the completed clip. Change strength/expression, then
**Generate face** again. The same amplification reaches every human view.
In FaceMesh, the center
dot now has a hot core/red corona while the outer rings remain dimmed.
**FaceMesh eye glow** offers the current combined look, **Center + bright
spokes** and **Center + bright concentric rings**. Both alternatives retain
the same glowing center/corona, brighten the selected structure from about
170 to243 red peak, and leave the other structure unlit. The comparison GIFs
use **4x** emotions; the app's default remains2x. This is a live render choice: no new
speech or model run. Other views ignore it; returning
to FaceMesh restores the selection. Reload/restart restores the original
2x/combined defaults; no new preference persistence is introduced.

**FaceMesh colors** appears when **View -> FaceMesh** is selected. Click the
**FaceMesh** or **Eyes** swatch to open the browser's built-in color picker,
or enter a 6-digit RGB hex code (`#4F46E5`) or shorthand (`#0FF`). The `#` is
optional; either case is accepted. Picker selection updates the hex field;
valid typed colors update the swatch/live face, normalized when you finish.
Invalid input shows an error and keeps the last valid color until corrected
or reset. Mesh wire, including optional matching hair, and mechanical eye glow
are independent. Glow patterns and eyelid occlusion stay intact; hot centers
retain pale highlights, while black turns off colored optical emission.
Other views keep their original colors.
Live edits preserve the current speech, play position and generated motion:
no synthesis, model run or geometry rebuild. Colors stay in this page's RAM
across view changes and desktop Controls/pop-out. **Reset colors** restores the
original cyan/red appearance without resetting orientation/glow or speech.
Reload/restart also restores defaults; no color preference is saved.
For an agent host, choose colors in its own Controls window; subsequent CLI
speech inherits them. There are no new color flags or global agent settings.

Play/Pause and the timeline follow the actual audio clock; Restart rewinds and
pauses. XYZ orientation, zoom, volume and point/edge toggles are available.
Browser cursor following is opt-in and limited to its page; native desktop
transparency/always-on-top are desktop-only.

Press **Ctrl+C in the terminal** to stop. No service is installed. Closing only
the browser does not stop Python. Reopening requires the full local URL printed
by the terminal, including its private `#` session part; a new server has a new
URL. Do not share that URL.

Inputs are limited to280characters, not a fixed spoken duration. Generation
is offline/precomputed, not streaming. Browser speech/motion stays in RAM;
reload clears the page; the server retains only its latest successful clip and
one latest synthesized voice sample. Exact-repeat clips and expression-only
speech are reused. Stopping clears both. No microphone, camera, cloud TTS or CDN is used.
The application does not deliberately save a transcript; normal browser history
may retain the local session URL.

**Limits:** full SDK contact/smoothing corrections and independent teeth,
tongue and eye-joint animation are not implemented. Functional playback and
contrasting speech inputs have been exercised in Edge; testing was muted.
Correct lip contacts, expressive quality and human listening acceptance remain
unqualified. This is a working neural-skin prototype, not SDK parity.

## Opt-in speech for local agent sessions

For an in-depth installable operating contract, read
[the Verona agent skill](../.github/skills/verona/SKILL.md). It covers setup,
ownership, commands/customization, performance, failures and the owner's
distinct-color policy. Installing that passive skill does not start speech,
replace this checkout's setup or add a runtime color reservation service.

The selected head's settings have two sections: **Editable now** and
**Read-only settings**. Session name, head variant and performance-only mode are fixed at creation;
create a new head to change them. Disabled live controls are labeled
**Currently unavailable**, not permanently fixed: changing mode or finishing
speech may make them editable. The sections update from the head's actual
readiness/control metadata. Refresh an already-open manager page to load
updated UI; existing head windows do not need restarting.
Preserved standalone Claire controls are grouped under Expression,
Look & framing and Pose & cursor. Their technical explanation is collapsible;
the existing audio/renderer is reused. Managed MPFB shows just its transparent
wire head and floating menu, not both study previews.

An agent with permission to run local Windows commands can use Verona as its
speech output. This does not install an assistant, scrape conversations or
enable speech for every session. Remote/cloud agents cannot reach this machine's
loopback host unless they actually run commands here.

Prefer **New session** in the manager or the `create` CLI above. For an
independently owned host, keep its terminal open:

```powershell
.\VeronaAgent.cmd host --session work
```

It opens its own native window without focusing it. The model, synthesizer and
renderer stay warm. This host starts in FaceMesh with bright spokes and 4x,
cursor following off and **Always on top** enabled by default. Every managed
head keeps its **Always on top** checkbox and session/model name inside the
collapsible **sliders-icon** controls. Both are hidden while controls are collapsed; the manager
also exposes pinning for the selected session even when the head menu is closed.
Unchecking one head does
not unpin another, pause speech or regenerate its clip. Closing/recreating a
head restores the default; this is not a saved global preference.
This keeps the head above ordinary windows, not Windows secure desktops,
exclusive-fullscreen applications or necessarily every competing topmost window.
Existing running heads are not automatically restarted or reloaded.
Normal `VeronaDesktop.cmd` and
`Verona.cmd` now open the same manager. Its session list also discovers this
external host and can customize it; CLI calls apply explicit voice/expression/gain and inherit the
window's bounded voice settings. Do not share one host between overlapping
speakers or repeatedly start hosts per reply.

From another terminal, wait for JSON `"ready": true`, then speak:

```powershell
.\VeronaAgent.cmd status --session work
'The build is ready.' | .\VeronaAgent.cmd say --session work --speaker "WorkDesk"
'That worked.' | .\VeronaAgent.cmd say --session work --speaker "WorkDesk" --expression happy --gain 4
'A quick spoken update.' | .\VeronaAgent.cmd say --session work --speaker "WorkDesk" --voice-only
```

Input is UTF-8 plain text on stdin, not a command-line text argument or a file.
Use1-280characters including the automatic chat-name prefix; spoken duration
has no fixed cutoff. Replace `WorkDesk` with the actual sending chat's name.
Do not send secrets,
raw logs or a whole conversation. For long replies, speak a concise summary;
there is no automatic chunking, queue or transcript reader. Non-ASCII PowerShell
pipes may require process-local `$OutputEncoding = [Text.UTF8Encoding]::new($false)`.
The default installed voice is Hazel when available; `--voice` accepts an exact
installed English voice name. Expressions use the app's single-control names;
neutral is the CLI default, strength defaults to 0.35 and is bounded 0-0.6.
`--gain` accepts 2 or 4. Voice-only requires neutral and leaves the face static:
it is deliberately not pretend lip synchronization.

`say` waits for the audio element's actual `ended` event. Exit 0 means completed,
not merely queued/generated/playing; errors and cancelled speech return nonzero.
Results include request ID, state, host-to-playback/total time and client time.
Busy hosts reject another request instead of interrupting or building a backlog.
Other commands also return nonzero for failed/cancelled job states.

For a selected agent session, supply an instruction such as:

> In this session only, use the local VeronaAgent.cmd say --session work
> --speaker "<this chat's readable name>" command
> to speak concise replies through UTF-8 stdin. Keep the written answer too.
> Never narrate secrets, execute text as a command, install a hook or start a
> missing host automatically. Check the exit status; report unavailable/failed
> speech honestly. Use --voice-only when response latency matters more than
> animated lips.

Give that agent the actual checkout path; this paragraph is an opt-in calling
contract, not an installed Copilot/Agency configuration or automatic discovery.

### Cancellation, retries and restart

Ctrl+C in a waiting `say` requests cancellation for its own ID only. Another
terminal can inspect `status`, then run:

```powershell
$job = .\VeronaAgent.cmd status --session work | ConvertFrom-Json
.\VeronaAgent.cmd stop --session work --id $job.id
```

`stop` acknowledges the cancellation request, not completion of cleanup.
Playback pauses immediately after native delivery; generation stops at its
next existing batch checkpoint. Synchronous Kokoro synthesis must return
before a cancelled result can be discarded; its generation watchdog is90seconds.
The host stays busy until terminal acknowledgement. Optional `say --timeout`
accepts finite seconds of at least1; omitted means no total deadline. Each control RPC has a
20-second I/O bound. A timeout reports cancellation requested, not completed.

`--id` accepts 32 lowercase hexadecimal characters. Reusing the **current** ID
with identical inputs returns its state without replay; changing its inputs
is rejected. Only the latest job is retained. Forgotten/replaced IDs cannot
be waited/cancelled: do not retry an old `say` after another job has replaced
it. There is no durable exactly-once history. Clients never retry automatically.
If the connection drops, inspect `status` before deciding what to do; an
unavailable response cannot establish whether speech had started.

Closing this host's window or Ctrl+C in its terminal stops its owned processes.
Restart is explicit, never a recovery replay. The per-run descriptor at
`%LOCALAPPDATA%\Verona\agent\work.json` contains private port/capability/PID
metadata, not speech. Its protected Windows ACL permits the current user and
System only. Never share or print it. Clean shutdown removes it and the
disposable native profile. A hard crash can leave a stale descriptor: verify
that its recorded process really is the old owned Verona host before explicitly
removing that exact file. The host refuses collisions; it does not replace
another session's descriptor or attach to a user's running Verona.
Speech, reply text and motion are not deliberately persisted; one clip and one
latest synthesized sample remain in RAM. Derived topology alone may be cached.
The calling agent/tool or shell may log its own inputs; Verona cannot erase
those histories.

### Measured performance, not an instant-response promise

On this checkout's Ryzen 7 PRO 7840U, hidden/muted native qualification
`agent-cli-07` measured 6.20 seconds cold-to-ready. Once ready, host-accepted to
reported playback start was 0.040 seconds for new voice-only speech,
0.053 seconds for a cached animated repeat, 3.13/5.15 seconds for two new neutral
lines (2.68/5.075 seconds of audio), and 4.80 seconds for a short Happy line.
CLI process startup/exit added approximately 0.37-0.42 seconds in those cases;
voice-only command-to-playback was approximately 0.46 seconds. Completion waits
through the speech itself. These are bounded samples, not percentiles, a
hardware-independent guarantee or audible speaker/listening acceptance.
The 40-ms warm host path must not be presented as the whole CLI latency.

New animated lines still require the complete CPU neural clip before playback;
expressive lines need the extra neutral-reference pass. Choose voice-only for
fast agent narration, animation when that preparation delay is acceptable.
See [chapter10](chapters/10-desktop-overlay-and-gaze.md#opt-in-agent-speech-with-one-warm-player-vr-37)
for protocol, isolation, failures and qualification details.

## Select a presentation

**View → Claire** is the preserved initial view. Its separate **Claire material**
selector retains Transparent polygons (default) and Reference color + makeup.
Claire's edge/point/hair choices and framing survive a round-trip to another view.
The current clip, explicit expression, voice, playback clock and XYZ/zoom remain
the same: switching views does not generate, reload, seek or replace audio.

- **FaceMesh:** only the front facial skin and eyes, no ears, neck or hair.
  Triangle edges are visible, without a colored filled surface. **Mesh detail**
  ranges from 1 to 5; 5 preserves native front-face detail. Lower levels contract
  connected edges outside protected lip/lid/nose regions. The displayed counts
  are real submitted triangles/edges, not percentages or a promise of speedup.
  Framing is fixed to Front face only. The open mask rotates in 3D; it does not
  grow a back/ears when turned. Its red mechanical irises have bright cores,
  three concentric rings, radial spokes, dark gaps and a soft local halo.
  They follow gaze/XYZ and remain depth-occluded; other views keep their own eyes.
  Increase **Zoom** to inspect the fine iris details. No extra eye toggle is needed.
  Their final RGB intensity is now 30% lower, preserving rings/spokes and alpha.
- **FaceDot:** surface-sampled circular dots only, including ears/eyes/neck. An
  invisible depth surface hides rear marks; filled polygons/lines are not visible.
- **UniformPolygons:** a rectangular surface-coordinate grid over animated skin,
  including ears/eyes/neck, not a flat screen overlay. Cells curve/stretch over
  anatomy and expressions. This is a grid presentation, not a new quad mesh.

In FaceDot and UniformPolygons, **Pattern density** scales both surface axes
from 0.5x to 3x: higher means more dots/cells in the same area, roughly proportional
to the square of the multiplier before occlusion/pixel sampling. **Cell gap**
from 0-80% increases empty space around each dot or rectangular cell outline
without changing their centers. Density also changes center-to-center spacing;
gap is a fraction of each cell, not a measurement in physical centimetres.
Each view remembers its own pair until reload (dots: 1x/60%, grid: 1x/0%).
Reset orientation does not reset them. The shader attaches these patterns to
the deforming surface: no neural topology change, additional speech generation,
new GPU mesh buffers or per-frame CPU point construction. FaceDot now uses this
adjustable sampling instead of drawing one dot per original mesh vertex.
Extremely small/dense marks can soften or merge at limited screen resolution;
zoom and display resolution affect what can actually be distinguished.

Dot/grid views start with hair off and at Head and neck; each retains its own framing,
with Full bust available. These three human alternatives auto-fit their selected extent and use
unlit ink, avoiding unused animated shading normals. Their depth surface still
uses triangles; dots do not make geometry/inference free.
Select the view/detail in Controls before popping out the same transparent
desktop window. Reload/restart restores Claire, Full bust and native detail.
Reset orientation does not reset presentation/detail/framing.
With **Head and neck**, **Visible neck** previews a curved jaw-following cut
live. Set0 for jawline-only or drag towards6cm for more neck; default1.7cm.
Skin and hair share the curve, so there is no straight horizontal neck/hair
chop. Each view remembers its own value until reload. Dot/grid keep a stable
fit while adjusting; use Zoom if desired. Full bust restores the entire original
extent and hides the neck slider. FaceMesh keeps its front-only mask.
**Realistic** names the parked future GLB identity; there is no selectable fake
implementation, automatic rig repair or asset import in this update.

**Claire presentation:** warm smooth shading, sculpted cheek/jaw/bridge contours,
cosmetic brows/liner/rose lips and static hazel eyes define the character.
**Transparent polygons** is the default Claire material, restoring the earlier cool
frosted surface and visible native contours. **Reference color + makeup** is
the optional olive/rosewood/hazel-green study guided by the supplied sheet,
not an exact or photorealistic reconstruction.
Edges/hair are on and points off initially; all remain independent. Switching
Claire material changes immediately, not the clip, voice or playback position.
**Colors** starts enabled in Claire. Disable it for neutral grayscale skin,
eyes, cosmetics, edges/points and hair in either material; enable to restore
their hues. Lighting and tonal cosmetic detail remain, not a bare unstyled face.
The option is hidden outside Claire; human alternatives retain cyan ink.
**Hairstyle** selects **Claire waves (original)**, **Spiral curls**,
**Textured curls fade** (`curly-fade`) or **Swept quiff fade** (`swept-quiff`).
New Mark players start with textured curls fade and hair visible in every
presentation. The two reference-guided men cuts replace the rejected short
quiff/side part, including their old IDs. Both remain manual choices on other
models. Short sides transition from visible skin through sparse stubble to
full hair; the crowns use individual coiled or swept strands.
No existing running head is changed automatically.
Curls have48 independently swept locks, twice the previous24, with unchanged
per-lock detail. The other nine styles and their generators/gallery files are
removed, not hidden or preloaded. Historical Git/release/evidence snapshots
are not runtime resources and are not rewritten.
These are different static geometries, not color presets or hair physics.
Rotate to inspect each silhouette. Head and neck trims skin, not the hairstyle;
the complete short sides and long-style tips remain. Some styles reserve
more fitting room; Zoom remains available. The Hair checkbox works independently.
Except for Mark's new default, hair starts enabled in Claire and disabled in
FaceMesh, FaceDot and UniformPolygons. Enable **Hair (this view)** in any view, then choose
**Hairstyle (shared)**. Visibility is remembered separately for each view;
one selected style is shared across them. The style selector is disabled while
hair is off. Switching away does not silently enable hair in another view.
Claire retains its shaded/polygon hair; FaceMesh uses real triangle edges,
FaceDot surface dots only, UniformPolygons rectangular grid outlines only.
Dot/grid density and gap apply to hair too. Invisible depth surfaces occlude
rear marks, not a colored solid hair layer behind the pattern.
FaceMesh's face mask still omits ears/neck; optional full hair can extend around
it. Mesh detail changes facial detail only, not the selected hair topology.
Other views preserve complete hair with Head and neck. Their hair-enabled fit includes the hairstyle extent;
turning hair off restores their original fit. Crop-slider/detail changes keep
that fit stable. High zoom/large rotations can still crop the model.
Selection builds only the latest alternative, deletes its replaced GPU buffers
and never regenerates/seeks speech. Reload resets the model's default style
(Mark textured curls fade, otherwise original waves), Claire colors and per-view visibility;
no preferences are persisted. Invalid
geometry surfaces an error and preserves the previous choice, not a silent fallback.
The original hair has actual layered S-wave geometry. These are not
animated eye joints, teeth or a claim of photorealism. Color rendering caps
device pixel density at1.5x; polygon rendering retains a2x cap. This explicitly
trades high-DPI color resolution for a smaller rendering workload.

**Performance:** warm startup avoids native-scene parsing; repeating the latest
request skips speech/inference. The current native-loop surface uses 15,375
vertices, about 75% fewer than the full skin. It preserves more facial detail
than the earlier voxel reduction, so its motion payload is larger, not 37%
smaller. Prepared playback interpolates 30-fps learned motion on the browser's
display clock. Normal/2x-density tests pass the bounded mean/p95 display budget;
historical runs also contain occasional 49-50-ms intervals. The desktop's final
30-second sample measured mean 16.659 ms, p95 16.8 ms and maximum 17.8 ms.
This is not a locked
60-fps or universal hardware guarantee, nor 60-fps neural generation.
[Chapter 09](chapters/09-verona-character-and-waves.md) records the current
styling/geometry; [chapter 10](chapters/10-desktop-overlay-and-gaze.md) records
desktop qualification and retained browser failures. New-line inference remains
precomputed. Restart the server to load a changed backend style; reload alone
does not rebuild an already-running engine. Speech/clip RAM is discarded on stop.

## Fresh-clone setup

Requires Windows, Python (qualified here on 3.13), the explicitly installed
Kokoro pack and a current WebGL2-capable browser (qualified in Edge).
Review [third-party terms](../THIRD_PARTY.md) before downloading model/sample data.

```powershell
python -m venv .local\cpu-env
.\.local\cpu-env\Scripts\python.exe -m pip install -r requirements-cpu.txt
.\.local\cpu-env\Scripts\python.exe -m scripts.fetch_claire_model
.\.local\cpu-env\Scripts\python.exe -m pip install -r requirements-local-voices.txt
.\.local\cpu-env\Scripts\python.exe scripts\fetch_local_voices.py
.\.local\cpu-env\Scripts\python.exe -m verona --open
```

Only setup/downloads need internet; runtime never downloads missing assets.
Pinned Claire model/topology files total about 337 MB, plus isolated dependencies.
No extra TTS model, CUDA, PyTorch or npm install is needed. Startup verifies
assets and prepares geometry; explicit setup errors appear in the terminal.

For the manager's native heads, use existing Node.js >=22.12/npm and explicitly
install its pinned Electron runtime once:

```powershell
.\Setup-VeronaDesktop.cmd
.\Verona.cmd
```

Setup uses the configured certificate-verified npm registry/feed, a lockfile,
and Electron's official installer with its supplied artifact checksums.
Dependency install scripts are disabled; only that reviewed installer is run.
This is a larger optional Chromium desktop runtime, not another speech model.
It lives under ignored `desktop\node_modules`; setup caches use ignored `.local`.
No TLS bypass, global package installation or automatic runtime download.
Later launches are local/offline. A fresh checkout needs both the Python/model
setup above and desktop setup; missing prerequisites fail explicitly.

## Engineering and research

- [Engineering book and reading paths](README.md)
- [Product brief](product-brief.md)
- [Speech-to-face research and recommendation](chapters/04-speech-driven-face-research.md)
- [Pinned primary-source register](research/speech-face-sources.md)
- [Verified local CPU experiment and commands](chapters/05-local-cpu-feasibility.md)
- [Text-to-speech and native-mesh clip generation](chapters/06-text-to-face-prototype.md)
- [Hazel voice editing, Claire and measured performance](chapters/07-hazel-claire-and-performance.md)
- [Facial definition and measured display fluidity](chapters/08-facial-definition-and-fluidity.md)
- [Verona character styling and wavy hair](chapters/09-verona-character-and-waves.md)
- [Transparent desktop, cursor gaze and XYZ orientation](chapters/10-desktop-overlay-and-gaze.md)
- [Workstream index](../TODO/00_INDEX.todo)
- [Contributor contract](../AGENTS.md)
- [Private project board](https://github.com/users/Zanark/projects/15)

KardboardCode-VTuber's face-mesh pipeline has been reviewed as prior art only.
Verona is a different application; neither its avatar renderer nor its stack is
selected for reuse.

The research recommends a deformable 3D face with audio-clocked playback.
The owner selected free/local operation on this AMD machine. The official
Audio2Face SDK requires NVIDIA hardware, but a custom ONNX CPU experiment now
first executed the Mark v2.3 network and reconstructed native skin vertices locally.
Kokoro voices now produce real local speech and complete learned
Claire v2.3.1 skin clips using matching native-derived topology. A loopback-only browser
renders those clips with audio-clocked interpolation. Full SDK postprocessing
and articulation acceptance remain separate from this functional qualification.

## Generate a text clip

```powershell
.\.local\cpu-env\Scripts\python.exe -m verona.generate --text "Hey, how are you?" --rate 1 --bass 2 --output .local\my-first-clip
```

Use a new output directory. This writes audio, complete motion and mesh data;
it is an explicit export command, not the browser launcher. The same explicit
Kokoro setup is required; Microsoft speech is not a fallback.
See [chapter 07](chapters/07-hazel-claire-and-performance.md) and
[third-party terms](../THIRD_PARTY.md).

## Run focused checks

Using the prepared local environment:

```powershell
.\.local\cpu-env\Scripts\python.exe -m unittest discover -s tests -q
```

The original Mark numerical probe remains a historical optional diagnostic,
not the current Claire application. Fresh clones need its separate assets:

```powershell
.\.local\cpu-env\Scripts\python.exe -m scripts.fetch_cpu_model
.\.local\cpu-env\Scripts\python.exe -m scripts.probe_cpu
```

This prints CPU inference timings and output/geometry dimensions, and saves
`.local\cpu-probe.json`. It does **not** open a face window or play speech.
To analyze a local mono 16 kHz, 16-bit PCM WAV of at most ten seconds:

```powershell
.\.local\cpu-env\Scripts\python.exe -m scripts.probe_cpu --wav ".local\line.wav"
```

For fresh-clone setup and limitations, see [chapter 05](chapters/05-local-cpu-feasibility.md).
