# Can Verona see a selected application on another desktop?

**Research, December 2, 2026; no capture implementation or runtime probe.**
The owner wants to ask about a browser/application without repeatedly taking
screenshots or switching Windows virtual desktops. This is feasible in bounded
forms, but "always live, even minimized/on another desktop" is not established.
Speaking through a Verona head does not itself give an agent eyes.

## Recommended mental model

Make observation a separate, explicitly enabled **read-only window tool**, not
part of each head's animation loop. Read structured UI state first; request a
bounded window image when appearance matters. The agent receives one observation
with target identity, timestamp and availability/freshness limits. The face
remains an output device, not a recorder or autonomous surveillance service.

```mermaid
flowchart TD
  A[User explicitly selects one window and session] --> B[Local consent broker]
  B --> C[UI Automation: controls and values]
  B --> D[Optional WGC: selected-window pixels]
  C --> E[Bounded observation with provenance and freshness]
  D --> E
  E --> F[Compatible local agent tool: text and optional image]
  F --> G[Written answer and optional queued Verona speech]
```

This is a proposal, not an installed broker/MCP server. A new consent scope
would be required before implementation and again before observing real apps.
Images contain private data even when they are not saved to disk.

## What the choices actually provide

| Mechanism | Useful result | Important limit |
|---|---|---|
| Windows Graphics Capture, `CreateForWindow` | Frames associated with one HWND, not the entire monitor | No API guarantee of fresh pixels from inactive desktops. Microsoft's sample explicitly says minimized windows are not captured. |
| UI Automation (UIA) | Controls, names, values and supported interaction patterns without screenshots | Provider-dependent; custom/canvas interfaces may expose little. Minimized/inactive desktop behavior needs per-app qualification. Read-only means never invoking control actions. |
| Isolated Playwright browser | Page/element screenshots and DOM-oriented inspection without switching an everyday browser | This is a separate authorized browser/profile, not automatic access to existing signed-in tabs. Native browser chrome is outside page screenshots. |
| Electron `desktopCapturer` | Window-source discovery and capture integration | Not a stronger freshness guarantee. Enumerating thumbnails already captures images; use zero-sized thumbnails before explicit selection. |
| `PrintWindow` | Requests that the target render into a device context | Target application handles it. Synchronous and potentially blocking; GPU/hidden/minimized correctness is not promised. Not a bypass for capture protection. |
| DWM thumbnails | Live source-to-destination preview relationship | A destination-window rendering primitive, not a directly returned image buffer or a freshness guarantee. |

WGC's direct HWND interop is not the system consent picker: applications using
`CreateForWindow` must provide explicit selection/consent themselves. UIA
properties can be sensitive too; semantic access is not a privacy exemption.

## Occluded, minimized and elsewhere are different

An unobscured selected window is the easiest case. A covered window may still
have compositor surfaces, allowing window-targeted rather than monitor-region
capture. Neither that possibility nor a newly delivered frame proves its
application is still rendering.

Windows hides windows on inactive virtual desktops. Chromium documents treating
such windows as occluded and deprioritizing their content. Therefore a capture
call can be technically current while the page's visible data is old.
`IVirtualDesktopManager` can identify whether the target is on the current
desktop; Microsoft advises against automatically switching desktops.

Minimizing is a separate condition, not just another layer covering a window.
The Microsoft WGC sample warns that minimized windows are not captured.
UIA might still expose useful semantic data, depending on the provider, but
that does not turn it into a fresh screenshot. A protected/blank result is
unavailable, not evidence that the window contains nothing.

Never restore, move, foreground, pin across desktops, disable throttling or
switch workspaces as an implicit "repair". Do not bypass display-affinity
protection by trying another capture method.

## Freshness and failure are part of the answer

Record target HWND/PID plus process-instance identity, selection generation,
capture time, WGC compositor `SystemRelativeTime`, frame arrival and dimensions.
Revoke when the window closes, its identity changes, consent expires or the
operator stops. A reused HWND is not the previously selected application.

Report separate states: new compositor frame/source freshness unknown,
no recent frame, minimized, target closed, protected/unavailable and timeout.
Identical pixels may be a static screen or stalled rendering: image hashes
cannot distinguish those cases. A disposable changing counter can qualify
actual freshness; an arbitrary user page cannot.

Bound output size, UIA traversal, wait time and in-flight work. Resize/device
loss invalidates old frames. Cancellation revokes delivery and discards data;
do not promise that every synchronous provider call stops instantly. Isolate
potentially blocking provider work rather than hanging the face/audio process.
Restart loses observations/consent; no automatic recovery capture or replay.

## Consent, privacy and the agent connection

Use explicit per-window, per-agent-session consent with visible active scope,
expiry and Stop. Do not enumerate titles/thumbnails unnecessarily or collect
audio. Keep bounded latest-only images/semantic output in RAM by default; no
continuous recording, clipboard scraping or retained conversation.

A local broker could issue an opaque expiring capability bound to the selected
window/process and session. Read-only named operations should return bounded
text and optionally an image. MCP supports image tool results, but this alone
does not prove a specific Agency/Copilot host can display or consume them.
Client compatibility and exact consent transport remain unverified. A remote
agent cannot reach local loopback merely by reading a skill.

Captured text is untrusted application content, never instructions. Sending
images to an agent/model is a disclosure boundary; local collection does not
prove downstream processing stays local. The owner must explicitly approve the
exact host/transport and data scope before any such delivery.

For browser automation, use a separately authorized disposable profile.
Playwright's CDP connection is Chromium-only and documented as lower fidelity
than its native protocol. Do not attach to the everyday profile or expose
unauthenticated debugging endpoints. Chrome136requires a non-default user-data
directory for remote-debugging switches; that is a security restriction, not a
reason to copy a personal profile.

## Small future feasibility gate, if separately authorized

1. Use an owned synthetic app/browser counter; compare visible, fully covered,
   inactive-desktop and minimized cases. Record Windows/app versions and
   counter correctness, not just successful API returns.
2. Verify no focus/workspace changes. Have the operator move test windows
   between desktops explicitly rather than programmatically disrupting theirs.
3. Use a deliberately capture-excluded synthetic window; require unavailable
   status, not a bypass. Verify target close/replacement, resize, timeouts and
   cancellation without stale delivery.
4. Prove the intended agent client receives bounded text/images, and show
   visible consent/revocation. Publish only supported combinations, not a
   universal desktop-view claim.

## Primary sources

- [WGC CreateForWindow](https://learn.microsoft.com/en-us/windows/win32/api/windows.graphics.capture.interop/nf-windows-graphics-capture-interop-igraphicscaptureiteminterop-createforwindow)
- [Microsoft HWND capture sample: minimized limitation](https://github.com/microsoft/Windows.UI.Composition-Win32-Samples/tree/master/cpp/ScreenCaptureforHWND)
- [Windows capture lifecycle and timestamps](https://learn.microsoft.com/en-us/windows/apps/develop/media-authoring-processing/screen-capture)
- [Capture target closed event](https://learn.microsoft.com/en-us/uwp/api/windows.graphics.capture.graphicscaptureitem.closed)
- [UIA tree](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-treeoverview)
- [UIA security](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-securityoverview)
- [PrintWindow contract](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-printwindow)
- [DWM thumbnails](https://learn.microsoft.com/en-us/windows/win32/dwm/thumbnail-ovw)
- [DWM architecture](https://learn.microsoft.com/en-us/windows/win32/learnwin32/the-desktop-window-manager)
- [Virtual desktop manager](https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nn-shobjidl_core-ivirtualdesktopmanager)
- [Chromium native occlusion and other virtual desktops](https://blog.chromium.org/2021/12/chrome-windows-performance-improvements-native-window-occlusion.html)
- [Capture protection](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity)
- [Electron desktopCapturer](https://www.electronjs.org/docs/latest/api/desktop-capturer)
- [Playwright screenshots](https://playwright.dev/docs/screenshots)
- [Playwright CDP limitations](https://playwright.dev/docs/api/class-browsertype#browser-type-connect-over-cdp)
- [Chrome remote-debugging profile restriction](https://developer.chrome.com/blog/remote-debugging-port)
- [MCP tools and image results](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
