from concurrent.futures import ThreadPoolExecutor
import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PLUGIN = Path(__file__).resolve().parents[1] / "plugins/pstack"
MODE = PLUGIN / "skills/poteto-mode"


class Resume(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name).resolve()
        self.repo = self.root / "project"
        self.repo.mkdir()
        self.env = dict(HOME=str(self.root), PATH="/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1")

    def command(self, *args):
        return subprocess.check_output(args, env=self.env, cwd=self.repo, text=True).strip()

    def start(self, playbook):
        return Path(self.command(sys.executable, MODE / "scripts/checkpoint.py",
                                 self.root / "run records", playbook, "只验证 PR #9"))

    def test_stack_survives_loss_of_session_and_temp_files(self):
        self.command("git", "init", "-q", "-b", "topic")
        self.command("git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                     "commit", "-q", "--allow-empty", "-m", "base")
        head = self.command("git", "rev-parse", "HEAD")
        (self.repo / "notes").write_text("user draft")
        self.command("git", "add", "notes")
        with tempfile.TemporaryDirectory() as scratch:
            self.env["TMPDIR"] = scratch
            run = self.start("autopilot-stack")
            self.command(PLUGIN / "skills/show-me-your-work/scripts/log.sh", run / "decisions.tsv",
                         "owner-1", "tested PR #9", "verify before handoff", head, "waiting on CI")
        self.env.pop("TMPDIR")
        self.command("git", "switch", "-q", "--detach")
        saved = json.loads((run / "run.json").read_text())
        self.assertTrue(run.is_absolute())
        self.assertEqual(saved["scope"], "只验证 PR #9")
        self.assertEqual(saved["merge_policy"], "never")
        self.assertEqual(saved["worktree"], str(self.repo))
        self.assertEqual(saved["head"], head)
        self.assertEqual(saved["branch"], "topic")
        self.assertEqual(saved["playbook"], str(MODE / "playbooks/autopilot-stack.md"))
        manifest = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(saved["plugin_version"], manifest["version"])
        self.assertEqual(self.command("git", "status", "--porcelain"), "A  notes")
        self.assertEqual(self.command("git", "show", ":notes"), "user draft")
        with (run / "decisions.tsv").open() as trail:
            row, = csv.DictReader(trail, delimiter="\t")
        self.assertEqual((row["evidence"], row["result"]), (head, "waiting on CI"))

    def test_each_run_gets_private_storage_even_outside_git(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.map(self.start, ["pause-safely", "autopilot-full"])
        self.assertNotEqual(first, second)
        for run in [first, second]:
            self.assertEqual(run.stat().st_mode & 0o077, 0)
            saved = json.loads((run / "run.json").read_text())
            self.assertIsNone(saved["head"])
            self.assertEqual(saved["merge_policy"], "requires current authorization")
