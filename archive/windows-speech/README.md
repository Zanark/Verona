# Archived Microsoft speech backend

The owner selected Kokoro-only operation in vr-105. These two source snapshots
preserve the Windows System.Speech implementation from commit
`717d67cd108de06dca362461870735ce8cf40987`; only their module descriptions changed.
They are not imported, selectable, a fallback, or a runnable standalone package.
Their relative imports intentionally refer to the former package layout.

Restoration requires a new explicit owner decision, implementation and tests
against the then-current voice ownership, settings and privacy contracts.
Do not copy them into the active package or restore the old mixed-provider
defaults merely to repair missing Kokoro setup. Historical reports and book
editions retain their original provider/count/measurement context.
