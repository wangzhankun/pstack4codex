#!/usr/bin/env bash
# Audit linked worktrees without removing them. "safe" still needs approval.
# Requires Git, Bash and Python 3. Origin or gh provides PR data. A dash in
# PR means no open PR was found. An unknown value requires manual review.
#
# Usage: worktree-audit.sh [-b|--base <ref>] [repo-path]
#   repo-path defaults to the current repo.
#   -b sets the ref the MERGED column checks against (e.g. origin/integration).
#   Defaults to the target of origin/HEAD, then origin/main or origin/master.
#   An origin/<branch> base triggers a fetch of that branch.
set -u
set -o pipefail

base=""
while [ $# -gt 0 ]; do
	case "$1" in
	-b|--base) [ $# -ge 2 ] || { echo "error: $1 needs a ref" >&2; exit 2; }; base="$2"; shift 2 ;;
	-h|--help) sed -n '2,/^set -u/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
	-*) echo "error: unknown option: $1" >&2; exit 2 ;;
	*) break ;;
	esac
done

repo="${1:-$(git rev-parse --show-toplevel 2>/dev/null)}"
[ -z "$repo" ] && { echo "not in a git repo; pass a repo path" >&2; exit 1; }
cd "$repo" || exit 1
git rev-parse --git-dir >/dev/null 2>&1 || { echo "error: not a git repo: $repo" >&2; exit 1; }

if [ -z "$base" ]; then
	for cand in "$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null)" origin/main origin/master; do
		[ -n "$cand" ] && git rev-parse --verify --quiet "$cand^{commit}" >/dev/null && { base="$cand"; break; }
	done
	[ -z "$base" ] && { echo "error: no base ref (origin/HEAD, origin/main, origin/master all missing); pass -b <ref>" >&2; exit 1; }
	echo "warn: no -b given; MERGED checks against $base" >&2
fi

fresh=yes
ref="$base"
case "$base" in
origin/*|refs/remotes/origin/*)
	ref="refs/remotes/${base#refs/remotes/}"
	git fetch origin "+refs/heads/${ref#refs/remotes/origin/}:$ref" --quiet 2>/dev/null || {
		fresh=no
		echo "warn: could not fetch $base; merge state unknown" >&2
	} ;;
esac
commit=$(git rev-parse --verify --quiet "$ref^{commit}") || { echo "error: base ref not found: $base" >&2; exit 1; }

echo "# base: $base"
printf "SIZE\tAGE\tMERGED\tDIRTY\tREMOTE\tPR\tLAST_CHAT\tBUCKET\tWORKTREE\n"

python3 - "$commit" "$fresh" "${CODEX_HOME:-$HOME/.codex}/sessions" <<'PYTHON' | sort -t$'\t' -k1,1 -rh
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

base, fresh, sessions = sys.argv[1:]
now = time.time()


def command(*args):
    return subprocess.check_output(args, stderr=subprocess.DEVNULL).decode(errors="surrogateescape").rstrip("\n")


def pull_requests():
    providers = (("origin", "all", "status", "headRef"), ("gh", "open", "state", "headRefName"))
    for tool, scope, state_key, head_key in providers:
        try:
            raw = command(tool, "pr", "list", "--state", scope, "--limit", "1000",
                          "--json", f"number,{state_key},{head_key}")
        except (OSError, subprocess.CalledProcessError):
            continue
        try:
            rows = json.loads(raw)
            if not isinstance(rows, list) or len(rows) >= 1000:
                break
            by_head = {}
            for row in rows:
                number, head, state = row["number"], row[head_key], row[state_key].lower()
                if type(number) is not int or number < 1 or not isinstance(head, str) or not head:
                    raise ValueError
                if state not in ("open", "draft", "merged", "closed"):
                    raise ValueError
                if head not in by_head or state in ("open", "draft"):
                    by_head[head] = f"#{number}/{state}"
            return by_head
        except (AttributeError, KeyError, TypeError, ValueError):
            break
    print("warn: PR list unavailable, invalid or incomplete. Verify PRs manually.", file=sys.stderr)
    return None


prs = pull_requests()
latest = {}
history_known = True
scan_errors = []
for root, folders, names in os.walk(sessions, onerror=scan_errors.append):
    if any(Path(root, folder).is_symlink() for folder in folders):
        history_known = False
    for name in names:
        if not name.endswith(".jsonl"):
            continue
        path = Path(root, name)
        try:
            timestamp = path.stat().st_mtime
            with path.open("rb") as stream:
                record = json.loads(stream.readline())
            cwd = Path(record["payload"]["cwd"])
            if record["type"] != "session_meta" or not cwd.is_absolute():
                raise ValueError
            cwd = cwd.resolve()
            latest[cwd] = max(latest.get(cwd, 0), timestamp)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError):
            history_known = False
if scan_errors:
    history_known = False
if not history_known:
    print("warn: Codex session index incomplete. Verify activity manually.", file=sys.stderr)


def changes(path):
    try:
        entries = command("git", "-C", path, "status", "--porcelain", "--untracked-files=normal").splitlines()
    except subprocess.CalledProcessError:
        return "unknown"
    if not entries:
        return "clean"
    tracked = sum(not line.startswith("??") for line in entries)
    return f"wip:{tracked}" if tracked else f"untracked:{len(entries)}"


def remote_state(branch, head):
    if not branch:
        return "detached"
    ref = f"refs/remotes/origin/{branch}"
    if subprocess.call(["git", "show-ref", "--verify", "--quiet", ref]):
        return "no-remote"
    if command("git", "rev-parse", ref) == head:
        return "pushed"
    return "ahead" + command("git", "rev-list", "--count", f"{ref}..{head}")


# The first record is the main checkout. Git NUL-delimits the paths and fields.
trees = command("git", "worktree", "list", "--porcelain", "-z")
for tree in trees.rstrip("\0").split("\0\0")[1:]:
    info = dict(field.partition(" ")[::2] for field in tree.split("\0"))
    path = Path(info["worktree"])
    if any(c in str(path) for c in "\t\n\r"):
        sys.exit("error: cannot represent a worktree path containing tabs or newlines")
    head = info["HEAD"]
    branch = info.get("branch", "")[len("refs/heads/"):]
    dirty = changes(path)
    pr = prs.get(branch, "-") if prs is not None and branch else "unknown"
    merged = "unknown"
    if head == "0" * len(head):
        age, remote = "unknown", "unborn"
    else:
        remote = remote_state(branch, head)
        created = int(command("git", "log", "-1", "--format=%ct", head))
        age = f"{int((now - created) // 86400)}d"
        if fresh == "yes":
            status = subprocess.call(["git", "merge-base", "--is-ancestor", head, base])
            merged = {0: "YES", 1: "no"}.get(status, "unknown")
    timestamp = max((t for cwd, t in latest.items() if cwd == path or path in cwd.parents), default=0)
    last = datetime.date.fromtimestamp(timestamp) if timestamp else ("-" if history_known else "unknown")

    if dirty != "clean":
        bucket = "hold-wip"
    elif pr.endswith(("/open", "/draft")):
        bucket = "hold-open-pr"
    elif timestamp and now - timestamp < 5 * 86400:
        bucket = "verify-recent-chat"
    elif merged == "YES" and pr != "unknown" and history_known and "locked" not in info:
        bucket = "safe"
    else:
        bucket = "review"

    try:
        size = command("du", "-sh", path).split()[0]
    except (OSError, subprocess.CalledProcessError):
        size = "?"
    print(size, age, merged, dirty, remote, pr, last, bucket, path, sep="\t")
PYTHON
