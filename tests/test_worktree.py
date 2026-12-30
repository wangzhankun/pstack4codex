import csv
import json
import subprocess
import tempfile
import unittest
from pathlib import Path


AUDIT = Path(__file__).resolve().parents[1] / "plugins/pstack/skills/poteto-mode/scripts/worktree-audit.sh"


class WorktreeAudit(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name).resolve()
        self.sessions = self.root / "codex/sessions"
        self.sessions.mkdir(parents=True)
        self.env = dict(HOME=str(self.root), CODEX_HOME=str(self.sessions.parent),
                        PATH=f"{self.root}:/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", LANG="C.UTF-8")
        self.repo = self.root / "repo"
        for tool in ["gh", "origin", "jq"]:
            self.stub(tool, "exit 127")
        self.git("init", "-q", "-b", "main", str(self.repo))
        self.git("-C", self.repo, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "commit", "-q", "--allow-empty", "-m", "base")
        self.tree = self.add("topic")

    def git(self, *args):
        subprocess.run(["git", *args], env=self.env, cwd=self.root, check=True)

    def stub(self, name, body):
        path = self.root / name
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o755)

    def add(self, branch):
        tree = self.root / branch
        self.git("-C", self.repo, "worktree", "add", "-q", "-b", branch, tree)
        return tree

    def audit(self, base="main"):
        result = subprocess.run([AUDIT, "-b", base, self.repo], cwd=self.root, env=self.env,
                                text=True, capture_output=True, check=True, timeout=10)
        self.warnings = result.stderr
        table = csv.DictReader(result.stdout.splitlines()[1:], delimiter="\t")
        return {Path(row["WORKTREE"]).name: row for row in table}

    def test_open_pr_wins_over_closed_without_jq(self):
        self.stub("gh", """echo '[{"number":15,"state":"CLOSED","headRefName":"topic"},
                             {"number":12,"state":"OPEN","headRefName":"topic"}]'""")
        self.add("absent")
        rows = self.audit()
        self.assertEqual(rows["topic"]["PR"], "#12/open")
        self.assertEqual(rows["topic"]["BUCKET"], "hold-open-pr")
        self.assertEqual(rows["absent"]["PR"], "-")
        self.assertEqual(rows["absent"]["BUCKET"], "safe")

    def test_origin_draft(self):
        self.stub("origin", """echo '[{"number":7,"status":"draft","headRef":"topic"}]'""")
        self.assertEqual(self.audit()["topic"]["BUCKET"], "hold-open-pr")

    def test_missing_or_invalid_pr_results_require_review(self):
        for body in ["exit 127", "echo '[]'; exit 1", "echo bad", "echo '{}'", "echo '[{}]'",
                     """echo '[{"number":1,"headRefName":"topic","state":"OTHER"}]'"""]:
            with self.subTest(body=body):
                self.stub("gh", body)
                row = self.audit()["topic"]
                self.assertEqual(row["PR"], "unknown")
                self.assertNotEqual(row["BUCKET"], "safe")
                self.assertIn("PR", self.warnings)

    def test_truncated_pr_list_cannot_rule_out_an_open_pr(self):
        self.stub("gh", """python3 -c 'import json
print(json.dumps([dict(number=i+1,state="OPEN",headRefName=str(i)) for i in range(1000)]))'""")
        self.assertEqual(self.audit()["topic"]["PR"], "unknown")

    def test_locked_and_staged_worktrees_stay_on_hold(self):
        self.stub("gh", "echo '[]'")
        self.git("-C", self.repo, "worktree", "lock", "--reason", "still active", self.tree)
        staged = self.add("staged")
        (staged / "notes").touch()
        self.git("-C", staged, "add", "notes")
        rows = self.audit()
        self.assertNotEqual(rows["topic"]["BUCKET"], "safe")
        self.assertEqual(rows["staged"]["BUCKET"], "hold-wip")

    def test_active_and_dirty_worktrees_stay_on_hold(self):
        self.stub("gh", "echo '[]'")
        recent = self.add("中文") / "src"
        recent.mkdir()
        header = {"type": "session_meta", "payload": {"cwd": str(recent)}}
        (self.sessions / "chat.jsonl").write_text(json.dumps(header) + "\n")
        (self.tree / "notes").touch()
        self.git("-C", self.tree, "config", "status.showUntrackedFiles", "no")
        rows = self.audit()
        self.assertEqual(rows["中文"]["BUCKET"], "verify-recent-chat")
        self.assertEqual(rows["topic"]["BUCKET"], "hold-wip")

    def test_stale_tracking_ref_is_not_merge_evidence(self):
        self.stub("gh", "echo '[]'")
        self.git("-C", self.repo, "update-ref", "refs/remotes/origin/main", "main")
        for base in ("origin/main", "refs/remotes/origin/main"):
            with self.subTest(base=base):
                row = self.audit(base)["topic"]
                self.assertEqual(row["MERGED"], "unknown")
                self.assertNotEqual(row["BUCKET"], "safe")
        self.git("-C", self.repo, "remote", "add", "origin", str(self.repo))
        self.assertEqual(self.audit("origin/main")["topic"]["BUCKET"], "safe")

    def test_active_chat_opened_through_a_symlink(self):
        self.stub("gh", "echo '[]'")
        alias = self.root / "alias"
        alias.symlink_to(self.tree, target_is_directory=True)
        header = {"type": "session_meta", "payload": {"cwd": str(alias)}}
        (self.sessions / "chat.jsonl").write_text(json.dumps(header) + "\n")
        self.assertEqual(self.audit()["topic"]["BUCKET"], "verify-recent-chat")

    def test_unreadable_session_folder_cannot_establish_inactivity(self):
        self.stub("gh", "echo '[]'")
        folder = self.sessions / "2026"
        folder.mkdir()
        header = {"type": "session_meta", "payload": {"cwd": str(self.tree)}}
        (folder / "chat.jsonl").write_text(json.dumps(header) + "\n")
        folder.chmod(0)
        self.addCleanup(folder.chmod, 0o700)
        try:
            list(folder.iterdir())
        except PermissionError:
            self.assertEqual(self.audit()["topic"]["BUCKET"], "review")
            self.assertIn("session", self.warnings)
        else:
            self.assertEqual(self.audit()["topic"]["BUCKET"], "verify-recent-chat")

    def test_unborn_branch_does_not_interrupt_the_audit(self):
        self.stub("gh", "echo '[]'")
        self.git("-C", self.add("new"), "switch", "-q", "--orphan", "unborn")
        rows = self.audit()
        self.assertEqual(rows["new"]["BUCKET"], "review")
        self.assertEqual(rows["new"]["MERGED"], "unknown")
        self.assertEqual(rows["new"]["AGE"], "unknown")
        self.assertEqual(rows["topic"]["BUCKET"], "safe")

    def test_unscanned_session_link_requires_review(self):
        self.stub("gh", "echo '[]'")
        (self.sessions / "linked").symlink_to(self.root, target_is_directory=True)
        self.assertEqual(self.audit()["topic"]["BUCKET"], "review")

    def test_unknown_session_history_or_branch_requires_review(self):
        self.stub("gh", "echo '[]'")
        self.git("-C", self.repo, "worktree", "add", "-q", "--detach", self.root / "detached")
        self.assertNotEqual(self.audit()["detached"]["BUCKET"], "safe")
        self.sessions.rmdir()
        self.assertNotEqual(self.audit()["topic"]["BUCKET"], "safe")
