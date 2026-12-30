import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

SOURCE = {"repository": "cursor/plugins", "branch": "main", "path": "pstack"}
VERSION = ".cursor-plugin/plugin.json"
ENTRY = re.compile(r"skills/([a-z0-9-]+)/SKILL\.md")
PLAY = re.compile(r"skills/poteto-mode/playbooks/([a-z0-9-]+)\.md")


def git(*args, cwd=None, data=None, env=None):
    return subprocess.check_output(["git", *args], cwd=cwd, input=data, env=env)


def oid(value):
    if not re.fullmatch("[a-f0-9]{40}", value):
        raise ValueError("Expected a full upstream commit ID")
    return value


@dataclass(frozen=True)
class Blob:
    mode: str
    sha: str


@dataclass
class Snapshot:
    commit: str
    tree: str
    files: dict[str, Blob]

    def names(self, pattern):
        return {match[1] for path in self.files if (match := pattern.fullmatch(path))}


def snapshot(repo, ref, previous=None):
    commit = git("rev-parse", "--verify", ref + "^{commit}", cwd=repo).decode().strip()
    tree = git("rev-parse", "--verify", commit + ":pstack", cwd=repo).decode().strip()
    if previous and tree == previous.tree:
        return Snapshot(commit, tree, previous.files)
    files = {}
    for item in git("ls-tree", "-rz", tree, cwd=repo).split(b"\0"):
        if not item:
            continue
        header, raw = item.split(b"\t", 1)
        name = raw.decode()
        if name != "LICENSE" and not name.startswith(("skills/", "agents/", "assets/")):
            continue
        mode, kind, sha = header.decode().split()
        if (mode not in ("100644", "100755") or kind != "blob"
                or not re.fullmatch(r"[a-zA-Z0-9_+@-][a-zA-Z0-9_.+@ /-]*", name)
                or any(part.startswith(".") for part in name.split("/"))):
            raise ValueError(f"Unsupported upstream entry {name!r}")
        files[name] = Blob(mode, sha)
    if not any(ENTRY.fullmatch(path) for path in files):
        raise ValueError("Missing upstream skills")
    return Snapshot(commit, tree, files)


def load(repo: Path, lock, target, remote):
    if any(lock.get(k) != v for k, v in SOURCE.items()):
        raise ValueError("Unexpected upstream. Only cursor/plugins main:pstack is supported.")
    base = oid(lock["commit"])
    ref = oid(target) if target else "refs/heads/main"
    if remote:
        git("init", "--quiet", "--bare", repo)
        git("remote", "add", "origin", "https://github.com/cursor/plugins.git", cwd=repo)
        git("config", "remote.origin.promisor", "true", cwd=repo)
        git("config", "remote.origin.partialclonefilter", "blob:none", cwd=repo)
        git("fetch", "--quiet", "--depth=1", "--no-tags", "--filter=blob:none",
            "origin", ref, base, cwd=repo)
        ref = "FETCH_HEAD"
    before = snapshot(repo, base)
    if before.tree != lock["tree"]:
        raise ValueError("Locked pstack tree does not match the base commit")
    after = snapshot(repo, ref, before)
    if target and after.commit != target:
        raise ValueError("Fetched a different upstream revision")
    if before.tree == after.tree:
        return before, after, []
    changed = sorted(p for p in before.files.keys() | after.files.keys()
                     if before.files.get(p) != after.files.get(p))
    if remote and changed:
        blobs = {s.files[p].sha for p in changed for s in (before, after) if p in s.files}
        blobs.add(git("rev-parse", f"{after.tree}:{VERSION}", cwd=repo).decode().strip())
        git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "--no-tags", "--quiet",
            "--no-write-fetch-head", "--filter=blob:none", "--stdin", "origin",
            data=("\n".join(sorted(blobs)) + "\n").encode(), cwd=repo)
    return before, after, changed
