"""Exact-commit source packaging and explicitly dispatched GitHub publication."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile

REPOSITORY = "Zanark/Verona"
ROOT_FILES = {
    ".gitattributes", ".gitignore", "AGENTS.md", "README.md", "CHANGELOG.md", "THIRD_PARTY.md",
    "requirements-cpu.txt", "requirements-local-voices.txt", "Setup-VeronaDesktop.cmd",
    "Verona.cmd", "VeronaAgent.cmd", "VeronaDesktop.cmd", "VeronaMpfb.cmd", "VeronaReference.cmd",
    ".github/workflows/release.yml",
}
PREFIXES = (".github/skills/verona/", "TODO/", "book/", "desktop/", "docs/",
            "scripts/", "tests/", "verona/", "archive/windows-speech/")
PRIVATE_PARTS = {".local", ".agent-context", ".git", "node_modules", "__pycache__", "recordings",
                 "profiles", "clients", "inbox"}
BLOCKED_SUFFIXES = {".onnx", ".npz", ".npy", ".wav", ".mp4", ".dll", ".exe", ".glb", ".obj",
                    ".ma", ".blend", ".mp3", ".flac", ".ogg", ".key", ".pem", ".zip", ".pdf"}


def command(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd).decode("utf-8")


def version_numbers(version):
    if not re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        raise ValueError("Supply a stable version such as v1.2.0.")
    return tuple(int(part) for part in version[1:].split("."))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def source_tree(root, commit):
    tree = {}
    for record in command("git", "ls-tree", "-r", "-z", "--full-tree", commit, cwd=root).split("\0"):
        if not record:
            continue
        metadata, name = record.split("\t", 1)
        mode, kind, blob = metadata.split()
        path = PurePosixPath(name)
        parts = {part.casefold() for part in path.parts}
        if (mode not in {"100644", "100755"} or kind != "blob"
                or path.is_absolute() or ".." in path.parts or "\\" in name
                or (name not in ROOT_FILES and not name.startswith(PREFIXES))
                or name.startswith(("book/output/", "book/editions/"))
                or PRIVATE_PARTS & parts or any(part.startswith(".env") for part in parts)
                or path.suffix.casefold() in BLOCKED_SUFFIXES):
            raise ValueError(f"Unreviewed or excluded release member: {name}")
        tree[name] = blob
    if not tree:
        raise ValueError("Source tree is empty.")
    return tree


def build(root, version, commit, output):
    version_numbers(version)
    if (not re.fullmatch(r"[a-f0-9]{40}", commit)
            or command("git", "rev-parse", "HEAD", cwd=root).strip() != commit):
        raise ValueError("Build must use the exact checked-out full commit SHA.")
    if command("git", "status", "--porcelain", cwd=root).strip():
        raise RuntimeError("Source checkout is dirty; commit reviewed changes before packaging.")
    tree = source_tree(root, commit)
    output.mkdir(parents=True, exist_ok=False)
    assets = output / "assets"
    assets.mkdir()
    archive = assets / f"Verona-{version}-source.zip"
    prefix = f"Verona-{version}/"
    command("git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive", "--format=zip",
            f"--prefix={prefix}", f"--output={archive}", commit, cwd=root)
    members = []
    with zipfile.ZipFile(archive) as stream:
        entries = [entry for entry in stream.infolist() if not entry.is_dir()]
        if {entry.filename for entry in entries} != {prefix + name for name in tree} or len(entries) != len(tree):
            raise RuntimeError("Archive membership differs from the canonical Git tree.")
        for entry in entries:
            name = entry.filename[len(prefix):]
            git_hash = hashlib.sha1(f"blob {entry.file_size}\0".encode("ascii"))
            sha256 = hashlib.sha256()
            with stream.open(entry) as source:
                while chunk := source.read(1024 * 1024):
                    git_hash.update(chunk)
                    sha256.update(chunk)
            if git_hash.hexdigest() != tree[name]:
                raise RuntimeError(f"Archive bytes differ from Git: {name}")
            members.append({"path": name, "bytes": entry.file_size,
                            "sha256": sha256.hexdigest(), "gitBlob": tree[name]})
    manifest = {
        "schemaVersion": 1, "repository": REPOSITORY, "tag": version, "sourceCommit": commit,
        "sourceTree": command("git", "rev-parse", f"{commit}^{{tree}}", cwd=root).strip(),
        "distribution": "Source/tests/docs/public preview media; no installer or prepared environment.",
        "qualification": "Canonical source packaging only; no neural, listening, visual or clean-machine rerun.",
        "archive": {"name": archive.name, "bytes": archive.stat().st_size, "sha256": digest(archive)},
        "files": members,
    }
    manifest_path = assets / "release-manifest.json"
    save(manifest_path, manifest)
    (assets / "SHA256SUMS.txt").write_text(
        "".join(f"{digest(path)}  {path.name}\n" for path in (archive, manifest_path)), encoding="ascii")
    release_notes = f"docs/releases/{version}.md"
    version_link = (
        f"[Version scope and milestone notes](https://github.com/{REPOSITORY}/blob/{commit}/{release_notes}).\n\n"
        if release_notes in tree else "")
    (output / "notes.md").write_text(
        f"# Verona {version}\n\nSource commit: [{commit}](https://github.com/{REPOSITORY}/commit/{commit}).\n\n"
        + version_link +
        "This Windows-local **source release** includes reviewed tracked source, tests, documentation "
        "and public preview media. It is not an executable installer. Models, voices, dependencies, "
        "private context, profiles, recordings and local book editions are not bundled.\n\n"
        f"[Setup and constraints](https://github.com/{REPOSITORY}/blob/{commit}/docs/prototype-guide.md).\n\n"
        "The release job verifies canonical Git bytes and uploaded/downloaded asset hashes. "
        "It does not rerun neural performance, independent listening, human visual acceptance or "
        "clean-machine installation. Consult the commit-pinned documentation for existing evidence.\n",
        encoding="utf-8")
    return manifest


def verify_assets(output):
    assets = output / "assets"
    manifest = json.loads((assets / "release-manifest.json").read_text(encoding="utf-8"))
    version_numbers(manifest["tag"])
    archive_name = f"Verona-{manifest['tag']}-source.zip"
    expected_names = {archive_name, "release-manifest.json", "SHA256SUMS.txt"}
    if {path.name for path in assets.iterdir()} != expected_names:
        raise RuntimeError("Release requires exactly the three prepared source assets.")
    checksums = {}
    for line in (assets / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  (.+)", line)
        if not match or match[2] in checksums:
            raise RuntimeError("Malformed or duplicate release checksum.")
        checksums[match[2]] = match[1]
    if set(checksums) != {archive_name, "release-manifest.json"}:
        raise RuntimeError("Checksum membership does not match the release.")
    for name, expected in checksums.items():
        if digest(assets / name) != expected:
            raise RuntimeError(f"Prepared release asset changed: {name}")
    if (manifest["repository"] != REPOSITORY or manifest["archive"]["name"] != archive_name
            or manifest["archive"]["sha256"] != checksums[archive_name]
            or manifest["archive"]["bytes"] != (assets / archive_name).stat().st_size):
        raise RuntimeError("Manifest archive identity does not match the prepared asset.")
    return manifest, {name: digest(assets / name) for name in sorted(expected_names)}


def api(endpoint, *args):
    result = json.loads(command("gh", "api", endpoint, *args))
    if isinstance(result, dict) and result.get("errors"):
        raise RuntimeError(f"GitHub query failed: {result['errors']}")
    return result


def publish(output):
    manifest, hashes = verify_assets(output)
    tag, commit = manifest["tag"], manifest["sourceCommit"]
    expected_context = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": REPOSITORY,
                        "GITHUB_REF": "refs/heads/main", "GITHUB_ACTOR": "Zanark", "GITHUB_SHA": commit}
    if any(os.environ.get(key) != value for key, value in expected_context.items()):
        raise RuntimeError("Publication requires a Zanark-dispatched main-branch Actions run at this commit.")
    query = """query($tag:String!,$ref:String!) {
      repository(owner:"Zanark",name:"Verona") {
        nameWithOwner isPrivate ref(qualifiedName:$ref) { target { oid } }
        release(tagName:$tag) { id } latestRelease { tagName }
      }
    }"""
    repository = api("graphql", "-f", f"query={query}", "-f", f"tag={tag}",
                     "-f", f"ref=refs/tags/{tag}")["data"]["repository"]
    if repository["nameWithOwner"] != REPOSITORY or repository["isPrivate"]:
        raise RuntimeError("Unexpected release repository or visibility.")
    if repository["ref"] or repository["release"]:
        raise RuntimeError("Tag or release already exists. Inspect it; never replay or overwrite publication.")
    latest = repository["latestRelease"]
    if latest and version_numbers(tag) <= version_numbers(latest["tagName"]):
        raise ValueError("New release version must be newer than the latest stable release.")
    generated = api(f"repos/{REPOSITORY}/releases/generate-notes", "--method", "POST",
                    "-f", f"tag_name={tag}", "-f", f"target_commitish={commit}")
    if not isinstance(generated.get("body"), str):
        raise RuntimeError("GitHub did not return generated change notes.")
    notes_path = output / "notes.md"
    notes = notes_path.read_text(encoding="utf-8") + "\n## Generated changes\n\n" + generated["body"] + "\n"
    notes_path.write_text(notes, encoding="utf-8")
    created_tag = api(f"repos/{REPOSITORY}/git/refs", "--method", "POST",
                      "-f", f"ref=refs/tags/{tag}", "-f", f"sha={commit}")
    if (created_tag["ref"] != f"refs/tags/{tag}" or created_tag["object"]["type"] != "commit"
            or created_tag["object"]["sha"] != commit):
        raise RuntimeError("New tag identity needs inspection; no release was attempted.")
    created_release = api(f"repos/{REPOSITORY}/releases", "--method", "POST",
                          "-f", f"tag_name={tag}", "-f", f"target_commitish={commit}",
                          "-f", f"name=Verona {tag}", "-f", f"body={notes}",
                          "-F", "draft=true", "-F", "prerelease=false")
    if (type(created_release.get("id")) is not int or created_release["id"] <= 0
            or created_release["tag_name"] != tag or not created_release["draft"]
            or created_release["target_commitish"] != commit):
        raise RuntimeError("New draft identity needs inspection; no asset upload was attempted.")
    command("gh", "release", "upload", tag, "--repo", REPOSITORY,
            *(str(output / "assets" / name) for name in hashes))
    release = api(f"repos/{REPOSITORY}/releases/{created_release['id']}")
    if (release["id"] != created_release["id"] or release["tag_name"] != tag
            or release["target_commitish"] != commit
            or not release["draft"] or release["prerelease"]
            or release["body"].replace("\r\n", "\n").strip() != notes.strip()
            or {asset["name"] for asset in release["assets"]} != set(hashes)
            or len(release["assets"]) != len(hashes)):
        raise RuntimeError("Draft metadata differs. Inspect the retained draft; do not retry.")
    for asset in release["assets"]:
        if (asset["state"] != "uploaded"
                or asset["size"] != (output / "assets" / asset["name"]).stat().st_size
                or asset.get("digest") not in (None, "sha256:" + hashes[asset["name"]])):
            raise RuntimeError("Uploaded asset metadata differs; draft retained.")
    download = output / "download"
    download.mkdir(exist_ok=False)
    command("gh", "release", "download", tag, "--repo", REPOSITORY, "--dir", str(download))
    if ({path.name for path in download.iterdir()} != set(hashes)
            or any(digest(download / name) != value for name, value in hashes.items())):
        raise RuntimeError("Downloaded assets differ; draft retained, not published.")
    if api(f"repos/{REPOSITORY}/git/ref/tags/{tag}")["object"]["sha"] != commit:
        raise RuntimeError("Tag changed during staging; draft retained, not published.")
    command("gh", "release", "edit", tag, "--repo", REPOSITORY, "--draft=false", "--latest")
    published = api(f"repos/{REPOSITORY}/releases/tags/{tag}")
    ref = api(f"repos/{REPOSITORY}/git/ref/tags/{tag}")
    latest = api(f"repos/{REPOSITORY}/releases/latest")
    if (published["id"] != release["id"] or published["draft"] or published["prerelease"]
            or not published["published_at"] or ref["object"]["sha"] != commit
            or latest["id"] != published["id"] or published["body"] != release["body"]
            or sorted((a["id"], a["name"], a["size"], a["state"], a.get("digest"))
                      for a in published["assets"]) !=
               sorted((a["id"], a["name"], a["size"], a["state"], a.get("digest"))
                      for a in release["assets"])):
        raise RuntimeError("Publication outcome needs inspection; do not replay this run.")
    receipt = {"tag": tag, "sourceCommit": commit, "releaseUrl": published["html_url"],
               "downloadedHashes": hashes, "published": True}
    save(output / "delivery.json", receipt)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as stream:
            stream.write(f"Published [{tag}]({receipt['releaseUrl']}) from `{commit}`; "
                         "all three assets downloaded and SHA-256 verified.\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    builder = commands.add_parser("build")
    builder.add_argument("--version", required=True)
    builder.add_argument("--commit", required=True)
    builder.add_argument("--output", type=Path, required=True)
    publisher = commands.add_parser("publish")
    publisher.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "build":
        result = build(Path.cwd(), args.version, args.commit, args.output.resolve())
        print(json.dumps({"tag": result["tag"], "sourceCommit": result["sourceCommit"],
                          "files": len(result["files"]), "archive": result["archive"]}))
    else:
        print(json.dumps(publish(args.output.resolve()), indent=2))


if __name__ == "__main__":
    main()
