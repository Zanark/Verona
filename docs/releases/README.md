# Creating a source release

The **Source release** Actions workflow is manual. Pushing commits, tags or
pull requests does not start it. Existing releases, including v1.1.0, remain
unchanged when this workflow is installed.

## Dispatch

1. Review and push the desired source to `main`.
2. As **Zanark**, open **Actions > Source release > Run workflow** on `main`.
3. Supply a new stable `vMAJOR.MINOR.PATCH`, for example `v1.2.0`.
   It must be newer than the latest stable release and have no existing tag
   or release, including a draft.
4. Monitor that exact run. Success includes its release link and full source
   SHA in the job summary; inspect the published release and its three assets.

An agent uses the existing approved credential runner, verifies the Zanark
login, dispatches `.github/workflows/release.yml` at `main` and retains the
returned/discovered exact run ID. It must not monitor an unrelated latest run,
blindly redispatch after a timeout, or infer publication from a successful push.
Dispatch/publication needs the owner's authority; preparing a workflow does
not grant it.

## Source, not an installer

`scripts/source_release.py:build` packages the **dispatch commit**, not a
moving branch or working-tree snapshot. A positive root/path allowlist admits
reviewed public sources, tests, documentation and previews, including inactive
Windows-speech source snapshots. It rejects private/generated paths,
symlinks/submodules and model/audio/executable/local-book binaries. The rule is
a distribution boundary, not a secret scanner: review committed public files.

Git archive members must exactly match the complete admitted tree and canonical
Git blob hashes. An `export-ignore` or `export-subst` rule that changes members
or bytes fails rather than silently publishing a different source tree.
Streaming hashes avoid retaining the entire media-heavy ZIP in memory.

Every release has:

- `Verona-<version>-source.zip`, with one versioned top-level directory.
- `release-manifest.json`, identifying the exact source/tree, each member's
  size/Git blob/SHA-256 and the archive's size/SHA-256.
- `SHA256SUMS.txt`, covering the archive and manifest.

The workflow generates a GitHub change list pinned to the dispatch commit and
adds explicit setup/distribution/qualification limits. It does not update the
README's historical release announcement, install dependencies, run Verona,
fetch models, rerun neural/media qualification or claim human acceptance.

## Publication and recovery

`scripts/source_release.py:publish` first checks the trusted Actions context,
repository visibility, version order and absence of the requested tag/release.
It exclusively creates a new tag at that exact commit, then creates **one new
draft**, uploads all three assets, checks metadata and
reads the draft by its creation response's numeric ID rather than relying on
the published-release-by-tag endpoint. It then
downloads every asset into a fresh directory. Only matching hashes permit
publishing that same draft as latest after rechecking the tag. It then verifies release identity,
unchanged asset metadata/body, published status, exact tag SHA and latest link.
Earlier release/tag resources are never edited.

Runs of this workflow are serialized with `cancel-in-progress: false`;
out-of-band writers still require operator coordination. There is
no automatic mutation retry. A timeout, cancellation, runner loss or failed
upload can leave a new tag without a release, or an unpublished draft.
A failure during final publication can leave a
published release despite a failed job. **Inspect the exact tag/release, assets
and run before recovery.** Rerunning refuses an existing draft/tag/release.
Do not delete a partial release, overwrite assets, move a tag or replay the
publication merely to obtain a green run. Recovery is an explicit operator
decision. Hosted temporary files are ephemeral; retain the run logs and
inspect any remote draft, not an assumed local recovery cache.

## Credentials and verification

The job rejects non-`main`, non-Zanark and other-repository runs before checkout.
Checkout is pinned to an immutable official action revision, with persisted Git
credentials disabled. The job has only `contents: write`; only the publication
step receives the ordinary repository `GITHUB_TOKEN` as `GH_TOKEN`.
No workstation PAT, Project credential or personal environment is uploaded.
No environment, deployment, scheduled trigger or pull-request trigger exists.

Focused checks use standard-library Python/Git fixtures:
`python -m unittest tests.test_source_release -v`. Workflow syntax is checked
with actionlint. These are packaging/publication-protocol checks, not a hosted
release run or app qualification. Tests mock GitHub mutations; authoring and
pushing the workflow alone publishes no release.
