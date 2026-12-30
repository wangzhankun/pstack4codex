"""Prepare a pstack update for review from two pinned upstream Git trees."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from adapt import adapt
from upstream import ENTRY, PLAY, SOURCE, VERSION, git, load

PLUGIN = "plugins/pstack/"
MANIFEST = PLUGIN + ".codex-plugin/plugin.json"
LOCK = "upstream.lock.json"
POLICY = b"policy:\n  allow_implicit_invocation: false\n"
HOST_DIRECTIVE = re.compile(
    rb"agent-transcripts/|\.cursor/projects/|\bAsk(?:User)?Question\b|"
    rb"\b(?:subagent_type|create-skill)\b|(?<![\w./])/loop\b"
)


@dataclass(frozen=True)
class File:
    mode: str
    data: bytes


def local_files():
    result = {}
    for item in git("ls-tree", "-rz", "HEAD:plugins/pstack").split(b"\0"):
        if item:
            header, path = item.split(b"\t", 1)
            result[path.decode()] = header.split()[0].decode()
    return result


def version(value):
    if not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise ValueError(f"Unsupported version {value!r}")
    return tuple(map(int, value.split(".")))


def merge(path, old, local, new, scratch):
    if old == new or local == new:
        return local
    if old == local:
        return new
    if None in (old, local, new):
        raise ValueError(f"{path}: overlapping addition, deletion or rename")
    if local.data == old.data or local.data == new.data:
        data = new.data
    elif new.data == old.data:
        data = local.data
    else:
        inputs = [scratch / name for name in ("local", "base", "incoming")]
        for target, entry in zip(inputs, (local, old, new)):
            target.write_bytes(entry.data)
        result = subprocess.run(["git", "merge-file", "-p", *inputs], stdout=subprocess.PIPE)
        if result.returncode:
            raise ValueError(f"{path}: conflicting edits")
        data = result.stdout
    return File(new.mode if old.mode != new.mode else local.mode, data)


def port(repo, before, after, changed, scratch):
    modes = local_files()
    errors = []
    updates = {}
    names = before.names(ENTRY) | after.names(ENTRY)

    def upstream(snapshot, path):
        blob = snapshot.files.get(path)
        if blob:
            data = git("cat-file", "blob", blob.sha, cwd=repo)
            return File(blob.mode, adapt(path, data, names))

    def local(path):
        if path in modes:
            if modes[path] not in ("100644", "100755"):
                raise ValueError(f"{path}: unexpected local file type")
            return File(modes[path], git("show", "HEAD:" + PLUGIN + path))

    for path in changed:
        try:
            if path.endswith("/agents/openai.yaml"):
                raise ValueError(f"{path}: reserved Codex policy")
            old, new = upstream(before, path), upstream(after, path)
            current = local(path)
            output = merge(path, old, current, new, scratch)
            if output == current:
                continue
            if output and path.endswith(".md"):
                previous = set(current.data.splitlines()) if current else set()
                if any(HOST_DIRECTIVE.search(line) for line in set(output.data.splitlines()) - previous):
                    raise ValueError(f"{path}: new host-specific instructions need review")
            updates[PLUGIN + path] = output
            entry = ENTRY.fullmatch(path)
            if entry and entry[1] != "setup-pstack" and (old is None or new is None):
                policy = f"skills/{entry[1]}/agents/openai.yaml"
                generated = File("100644", POLICY)
                if local(policy) not in (None, generated):
                    raise ValueError(f"{policy}: custom Codex policy")
                updates[PLUGIN + policy] = generated if new else None
        except ValueError as exc:
            errors.append(str(exc))
    if errors:
        raise ValueError(f"Upstream {before.commit} to {after.commit}\n" + "\n".join(errors))
    return updates


def metadata(repo, after, updates):
    upstream_version = json.loads(git("show", f"{after.tree}:{VERSION}", cwd=repo))["version"]
    lock = dict(SOURCE, commit=after.commit, tree=after.tree, upstreamVersion=upstream_version,
                skillCount=len(after.names(ENTRY)), playbookCount=len(after.names(PLAY)))
    manifest = Path(MANIFEST).read_text()
    current = json.loads(manifest)["version"]
    major, minor, patch = version(current)
    release = max((major, minor, patch + 1), version(upstream_version))
    number = ".".join(map(str, release)) if updates else current
    if current != number:
        manifest, count = re.subn(r'"version": "[0-9.]+"', f'"version": "{number}"', manifest)
        if count != 1:
            raise ValueError("Unexpected Codex version field")
        updates[MANIFEST] = File("100644", manifest.encode())

    readme = Path("README.md").read_text()
    replacements = [
        (r"cursor/plugins/tree/[a-f0-9]{40}/pstack", f"cursor/plugins/tree/{after.commit}/pstack"),
        (r"移植版 [0-9.]+ 基于上游 [0-9.]+", f"移植版 {number} 基于上游 {upstream_version}"),
        (r"包含 \d+ 个技能、\d+ 个任务流程", f"包含 {lock['skillCount']} 个技能、{lock['playbookCount']} 个任务流程"),
    ]
    for pattern, replacement in replacements:
        readme, count = re.subn(pattern, replacement, readme)
        if count != 1:
            raise ValueError("Update the README release summary before syncing")
    updates["README.md"] = File("100644", readme.encode())
    updates[LOCK] = File("100644", (json.dumps(lock, indent=2) + "\n").encode())
    return upstream_version, number


def stage(updates, scratch):
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Use a clean checkout for --apply")
    index = dict(os.environ, GIT_INDEX_FILE=str(scratch / "index"))
    git("read-tree", "HEAD", env=index)
    for path, entry in updates.items():
        if entry is None:
            git("update-index", "--force-remove", "--", path, env=index)
        else:
            sha = git("hash-object", "-w", "--stdin", data=entry.data).decode().strip()
            git("update-index", "--add", "--cacheinfo", entry.mode, sha, path, env=index)
    patch = git("diff", "--cached", "--binary", "--no-renames", "--no-ext-diff", env=index)
    git("apply", "--index", "--whitespace=nowarn", "-", data=patch)


def prepare(args, scratch):
    lock = json.loads(Path(LOCK).read_text())
    repo = args.source or scratch / "upstream.git"
    before, after, changed = load(repo, lock, args.target, args.source is None)
    if not changed:
        return f"No pstack implementation changes. Upstream tree `{after.tree}`."
    updates = port(repo, before, after, changed, scratch)
    upstream_version, number = metadata(repo, after, updates)
    if args.apply:
        stage(updates, scratch)
    changes = []
    for name in changed:
        action = "added" if name not in before.files else "removed" if name not in after.files else "updated"
        changes.append(f"- {action} `{name}`")
    if len(changes) > 24:
        changes[24:] = [f"- {len(changes) - 24} more files. See the full diff."]
    return "\n".join([
        "## Why", f"Track [pstack {upstream_version}](https://github.com/cursor/plugins/tree/{after.commit}/pstack) in Codex {number}.",
        "", "## What changed", *changes, "", "## Scope",
        f"Upstream `{before.commit}` to `{after.commit}`. Only pstack implementation paths are imported.",
        "", "## Verification",
        "Review the Codex adaptations and the regression run before merging. This workflow never approves or merges PRs.",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Local upstream Git repository for offline replay")
    parser.add_argument("--target", help="Pin a full upstream commit ID instead of main")
    parser.add_argument("--apply", action="store_true", help="Stage the candidate in a clean checkout")
    parser.add_argument("--report", type=Path, help="Write Markdown outside the checkout")
    args = parser.parse_args()
    if args.report and args.report.resolve().is_relative_to(Path.cwd().resolve()):
        parser.error("Keep --report outside the checkout")
    status = 0
    try:
        with tempfile.TemporaryDirectory() as tmp:
            report = prepare(args, Path(tmp))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        details = "\n".join("    " + line for line in str(exc).splitlines())
        report = f"## Sync stopped\n\nReview the upstream changes before retrying.\n\n{details}"
        status = 1
    if args.report:
        args.report.write_text(report + "\n")
    print(report)
    return status


if __name__ == "__main__":
    sys.exit(main())
