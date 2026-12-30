import argparse
import json
from pathlib import Path
import subprocess
import tempfile


def git(*args):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    return result.stdout.rstrip("\n") if result.returncode == 0 else None


mode = Path(__file__).resolve().parents[1]
plugin = json.loads((mode.parents[1] / ".codex-plugin/plugin.json").read_text())
plays = {path.stem: path for path in (mode / "playbooks").glob("*.md")}
parser = argparse.ArgumentParser(description="Create a private pstack run directory.")
parser.add_argument("parent", type=Path)
parser.add_argument("playbook", choices=sorted(plays))
parser.add_argument("scope", help="Queue, authorized actions and stop conditions, without secrets")
args = parser.parse_args()

record = {
    "plugin_version": plugin["version"],
    "playbook": str(plays[args.playbook]),
    "scope": args.scope,
    "merge_policy": "never" if args.playbook == "autopilot-stack" else "requires current authorization",
    "worktree": git("rev-parse", "--show-toplevel") or str(Path.cwd()),
    "branch": git("symbolic-ref", "--short", "-q", "HEAD"),
    "head": git("rev-parse", "--verify", "HEAD"),
}
args.parent.mkdir(parents=True, exist_ok=True)
run = Path(tempfile.mkdtemp(prefix="pstack-", dir=args.parent.resolve()))
(run / "run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(run)
