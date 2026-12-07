import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import source_release as release


class SourceReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / "source"
        self.root.mkdir()
        self.output = self.base / "release"
        self.git("init", "--quiet")
        (self.root / "README.md").write_bytes(b"Canonical source.\nSecond line.\n")
        self.commit()

    def git(self, *args):
        env = {**os.environ, "GIT_AUTHOR_NAME": "Zanark", "GIT_AUTHOR_EMAIL": "zanarkdev@gmail.com",
               "GIT_COMMITTER_NAME": "Zanark", "GIT_COMMITTER_EMAIL": "zanarkdev@gmail.com"}
        return subprocess.check_output(
            ["git", "-c", "core.autocrlf=false", "-c", f"core.hooksPath={self.base / 'no-hooks'}", *args],
            cwd=self.root, env=env).decode("utf-8").strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Synthetic source-release fixture")
        self.sha = self.git("rev-parse", "HEAD")

    def build(self):
        return release.build(self.root, "v1.2.0", self.sha, self.output)

    def test_exact_git_bytes_manifest_and_untracked_ignored_data_boundary(self):
        (self.root / ".gitignore").write_text(".local/\n", encoding="ascii")
        self.commit()
        private = self.root / ".local"
        private.mkdir()
        (private / "private.txt").write_text("Synthetic excluded fixture", encoding="ascii")
        manifest = self.build()
        verified, hashes = release.verify_assets(self.output)
        self.assertEqual(verified, manifest)
        self.assertEqual(set(hashes), {"Verona-v1.2.0-source.zip", "release-manifest.json", "SHA256SUMS.txt"})
        self.assertEqual(manifest["sourceCommit"], self.sha)
        with zipfile.ZipFile(self.output / "assets" / manifest["archive"]["name"]) as archive:
            self.assertEqual(archive.read("Verona-v1.2.0/README.md"), b"Canonical source.\nSecond line.\n")
            self.assertFalse(any(".local" in name for name in archive.namelist()))
        with self.assertRaises(FileExistsError):
            self.build()

    def test_archive_attributes_cannot_silently_change_git_members_or_bytes(self):
        for attribute in ("export-ignore", "export-subst"):
            with self.subTest(attribute=attribute):
                (self.root / "README.md").write_bytes(b"$Format:%H$\n")
                (self.root / ".gitattributes").write_text(f"README.md {attribute}\n", encoding="ascii")
                self.commit()
                self.output = self.base / attribute
                with self.assertRaisesRegex(RuntimeError, "Archive"):
                    self.build()

    def test_version_notes_link_is_pinned_to_the_packaged_commit(self):
        notes = self.root / "docs" / "releases" / "v1.2.0.md"
        notes.parent.mkdir(parents=True)
        notes.write_text("# Milestone 2\n", encoding="utf-8")
        self.commit()
        self.build()
        text = (self.output / "notes.md").read_text(encoding="utf-8")
        self.assertIn(f"/blob/{self.sha}/docs/releases/v1.2.0.md", text)
        self.assertNotIn("/blob/main/", text)

    def test_bad_version_dirty_checkout_and_wrong_commit_fail_before_output(self):
        for version in ("../v1.2.0", "--help", "v01.2.0", "v1.2.0;echo bad", "v1.2.0-rc.1"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                release.build(self.root, version, self.sha, self.output)
        with self.assertRaises(ValueError):
            release.build(self.root, "v1.2.0", "0" * 40, self.output)
        (self.root / "README.md").write_text("Uncommitted", encoding="ascii")
        with self.assertRaisesRegex(RuntimeError, "dirty"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_tracked_private_paths_binaries_links_and_unreviewed_roots_are_refused(self):
        for name, mode in (("docs/.env.local", "100644"), ("book/editions/private.md", "100644"),
                           ("verona/profiles/session.json", "100644"), ("docs/audio.wav", "100644"),
                           ("unknown.txt", "100644"), ("docs/link.md", "120000")):
            with self.subTest(name=name), patch.object(
                    release, "command", return_value=f"{mode} blob {'a' * 40}\t{name}\0"):
                with self.assertRaisesRegex(ValueError, "release member"):
                    release.source_tree(self.root, self.sha)

    def test_tampered_asset_and_duplicate_checksums_are_refused(self):
        self.build()
        assets = self.output / "assets"
        archive = assets / "Verona-v1.2.0-source.zip"
        original = archive.read_bytes()
        archive.write_bytes(b"Changed")
        with self.assertRaisesRegex(RuntimeError, "asset changed"):
            release.verify_assets(self.output)
        archive.write_bytes(original)
        checksums = assets / "SHA256SUMS.txt"
        lines = checksums.read_text(encoding="ascii")
        checksums.write_text(lines + lines.splitlines()[0] + "\n", encoding="ascii")
        with self.assertRaisesRegex(RuntimeError, "duplicate"):
            release.verify_assets(self.output)

    def publisher(self, *, collision=False, latest="v1.1.0", corrupt_download=False, fail_create=False,
                  moved_tag=False, fail_tag=False):
        self.build()
        commands = []
        published = False

        def fake_command(*args, **kwargs):
            nonlocal published
            commands.append(args)
            if args[:3] == ("gh", "release", "download"):
                for source in (self.output / "assets").iterdir():
                    shutil.copyfile(source, self.output / "download" / source.name)
                if corrupt_download:
                    (self.output / "download" / "Verona-v1.2.0-source.zip").write_bytes(b"Changed upload")
            if args[:3] == ("gh", "release", "edit"):
                published = True
            return ""

        def fake_api(endpoint, *args):
            if endpoint == "graphql":
                return {"data": {"repository": {
                    "nameWithOwner": release.REPOSITORY, "isPrivate": False,
                    "ref": {"target": {"oid": self.sha}} if collision == "tag" else None,
                    "release": {"id": 42} if collision == "release" else None,
                    "latestRelease": {"tagName": latest}}}}
            if endpoint.endswith("/generate-notes"):
                return {"body": "* Synthetic change"}
            if endpoint.endswith("/git/refs"):
                if fail_tag:
                    raise subprocess.CalledProcessError(1, ["gh", "api", endpoint])
                return {"ref": "refs/tags/v1.2.0", "object": {"type": "commit", "sha": self.sha}}
            if endpoint.endswith("/releases") and fail_create:
                raise subprocess.CalledProcessError(1, ["gh", "api", endpoint])
            if endpoint.endswith(("/releases", "/releases/42", "/releases/tags/v1.2.0")):
                if endpoint.endswith("/releases/tags/v1.2.0") and not published:
                    raise subprocess.CalledProcessError(1, ["gh", "api", endpoint], stderr="HTTP 404")
                return {
                    "id": 42, "tag_name": "v1.2.0", "target_commitish": self.sha,
                    "draft": not published, "prerelease": False, "published_at": "fixture" if published else None,
                    "html_url": "https://github.com/Zanark/Verona/releases/tag/v1.2.0",
                    "body": (self.output / "notes.md").read_text(encoding="utf-8"),
                    "assets": [{"id": i, "name": path.name, "size": path.stat().st_size, "state": "uploaded",
                                "digest": "sha256:" + release.digest(path)}
                               for i, path in enumerate(sorted((self.output / "assets").iterdir()))]}
            if endpoint.endswith("/git/ref/tags/v1.2.0"):
                return {"object": {"sha": "0" * 40 if moved_tag else self.sha}}
            if endpoint.endswith("/releases/latest"):
                return {"id": 42}
            raise AssertionError(f"Unexpected API call: {endpoint}")

        context = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": release.REPOSITORY,
                   "GITHUB_REF": "refs/heads/main", "GITHUB_ACTOR": "Zanark", "GITHUB_SHA": self.sha,
                   "GITHUB_STEP_SUMMARY": str(self.base / "summary.md")}
        self.enterContext(patch.dict(os.environ, context))
        api = self.enterContext(patch.object(release, "api", side_effect=fake_api))
        self.enterContext(patch.object(release, "command", side_effect=fake_command))
        return commands, api

    def test_only_a_verified_draft_is_published_and_receipted(self):
        commands, api = self.publisher()
        receipt = release.publish(self.output)
        self.assertTrue(receipt["published"])
        self.assertEqual(receipt["sourceCommit"], self.sha)
        self.assertEqual(json.loads((self.output / "delivery.json").read_text(encoding="utf-8")), receipt)
        mutations = [args[2] for args in commands if args[2] in {"upload", "edit"}]
        self.assertEqual(mutations, ["upload", "edit"])
        creates = [call for call in api.call_args_list if call.args[0].endswith("/releases")]
        self.assertEqual(len(creates), 1)
        self.assertIn("draft=true", creates[0].args)
        self.assertTrue(any(call.args[0].endswith("/releases/42") for call in api.call_args_list))

    def test_collision_and_nonincreasing_version_never_mutate(self):
        commands, _ = self.publisher(collision="release")
        with self.assertRaisesRegex(RuntimeError, "already exists"):
            release.publish(self.output)
        self.assertEqual(commands, [])

    def test_existing_tag_without_a_release_is_not_adopted(self):
        commands, api = self.publisher(collision="tag")
        with self.assertRaisesRegex(RuntimeError, "already exists"):
            release.publish(self.output)
        self.assertEqual(commands, [])
        self.assertEqual(api.call_count, 1)

    def test_old_version_is_not_made_latest(self):
        commands, _ = self.publisher(latest="v1.2.0")
        with self.assertRaisesRegex(ValueError, "newer"):
            release.publish(self.output)
        self.assertEqual(commands, [])

    def test_corrupt_download_leaves_draft_unpublished(self):
        commands, _ = self.publisher(corrupt_download=True)
        with self.assertRaisesRegex(RuntimeError, "Downloaded assets"):
            release.publish(self.output)
        self.assertEqual(sum(args[2] == "upload" for args in commands), 1)
        self.assertFalse(any(args[2] == "edit" for args in commands))
        self.assertFalse((self.output / "delivery.json").exists())

    def test_uncertain_create_is_not_replayed_or_published(self):
        commands, api = self.publisher(fail_create=True)
        with self.assertRaises(subprocess.CalledProcessError):
            release.publish(self.output)
        self.assertEqual(sum(call.args[0].endswith("/releases") for call in api.call_args_list), 1)
        self.assertFalse(any(args[2] == "upload" for args in commands))
        self.assertFalse(any(args[2] == "edit" for args in commands))

    def test_uncertain_tag_creation_stops_before_draft_creation(self):
        commands, api = self.publisher(fail_tag=True)
        with self.assertRaises(subprocess.CalledProcessError):
            release.publish(self.output)
        self.assertEqual(commands, [])
        self.assertEqual(sum(call.args[0].endswith("/git/refs") for call in api.call_args_list), 1)

    def test_tag_changed_during_staging_is_never_published(self):
        commands, _ = self.publisher(moved_tag=True)
        with self.assertRaisesRegex(RuntimeError, "Tag changed"):
            release.publish(self.output)
        self.assertTrue(any(args[2] == "upload" for args in commands))
        self.assertFalse(any(args[2] == "edit" for args in commands))

    def test_wrong_actor_or_ref_cannot_reach_the_api(self):
        commands, api = self.publisher()
        for key, value in (("GITHUB_ACTOR", "Other"), ("GITHUB_REF", "refs/heads/unreviewed")):
            with self.subTest(key=key), patch.dict(os.environ, {key: value}):
                with self.assertRaisesRegex(RuntimeError, "Zanark-dispatched"):
                    release.publish(self.output)
        api.assert_not_called()
        self.assertEqual(commands, [])


if __name__ == "__main__":
    unittest.main()
