import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
SYNC = REPO / "scripts/sync-upstream/sync.py"
MANIFEST = Path(".codex-plugin/plugin.json")
ENTRY = Path("skills/demo/SKILL.md")
POLICY = ENTRY.parent / "agents/openai.yaml"
SCRIPT = ENTRY.parent / "scripts/run.sh"
SKILL = """---
name: demo
description: "Use demo."
---

First line.
Keep this.
Keep that.
Last line.
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class UpstreamSync(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.env = dict(PATH=os.environ["PATH"], HOME=str(root), GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", LANG="C.UTF-8")
        self.source = root / "upstream"
        self.port = root / "port"
        self.report = root / "report.md"
        for repo in self.source, self.port:
            repo.mkdir()
            self.git(repo, "init", "-q", "-b", "main")

        self.upstream = self.source / "pstack"
        self.local = self.port / "plugins/pstack"
        for plugin in self.upstream, self.local:
            write(plugin / SCRIPT, "#!/bin/sh\necho old\n")
            (plugin / SCRIPT).chmod(0o755)
        write(self.upstream / ENTRY, SKILL)
        write(self.upstream / ".cursor-plugin/plugin.json", '{"name":"pstack","version":"0.5.0"}')
        self.commit(self.source)

        rules = "Read [Codex execution rules](../../CODEX.md) once per session before using this skill."
        codex = SKILL.replace("First line.", rules + "\n\nFirst line.")
        write(self.local / ENTRY, codex.replace("Last line.", "Local Codex instructions."))
        write(self.local / POLICY, "policy:\n  allow_implicit_invocation: false\n")
        write(self.local / "CODEX.md", "Local execution rules")
        self.lock = self.port / "upstream.lock.json"
        lock = json.loads((REPO / self.lock.name).read_text())
        manifest = json.loads((REPO / "plugins/pstack" / MANIFEST).read_text())
        write(self.port / "README.md", (REPO / "README.md").read_text())
        write(self.local / MANIFEST, json.dumps(dict(manifest, version="0.5.1"), indent=2))
        lock.update(commit=self.git(self.source, "rev-parse", "HEAD"),
                    tree=self.git(self.source, "rev-parse", "HEAD:pstack"),
                    upstreamVersion="0.5.0", skillCount=1, playbookCount=0)
        write(self.lock, json.dumps(lock))
        self.commit(self.port)

    def git(self, repo, *args):
        return subprocess.check_output(["git", *args], cwd=repo, env=self.env, text=True).strip()

    def commit(self, repo):
        self.git(repo, "add", ".")
        self.git(repo, "-c", "user.name=Sync", "-c", "user.email=sync@example.org",
                 "commit", "-qm", "fixture")

    def sync(self, apply=True, rejected=None):
        status = self.git(self.port, "status", "--porcelain")
        target = self.git(self.source, "rev-parse", "HEAD")
        command = [sys.executable, SYNC, "--source", self.source, "--target", target, "--report", self.report]
        if apply:
            command.append("--apply")
        result = subprocess.run(command, cwd=self.port, env=self.env, text=True, capture_output=True, timeout=20)
        if rejected:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(rejected), self.report.read_text())
        else:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        if rejected or not apply:
            self.assertEqual(self.git(self.port, "status", "--porcelain"), status)
        return target

    def test_unrelated_plugins_and_excluded_pstack_files_do_nothing(self):
        write(self.source / "other/skills/extra/SKILL.md", SKILL)
        self.commit(self.source)
        self.sync()
        self.assertEqual(self.git(self.port, "status", "--porcelain"), "")
        for name in ("docs/guide.md", "automations/benny/skills/extra/SKILL.md", "README.md"):
            write(self.upstream / name, "ignored")
        write(self.upstream / ".cursor-plugin/plugin.json", '{"name":"pstack","version":"0.5.1"}')
        self.commit(self.source)
        self.sync()
        self.assertEqual(self.git(self.port, "status", "--porcelain"), "")

    def test_preview_merge_and_rerun(self):
        write(self.upstream / ENTRY, SKILL.replace("First line.", "Upstream improvement."))
        write(self.upstream / SCRIPT, "#!/bin/sh\necho new\n")
        write(self.upstream / "CODEX.md", "Not owned by upstream")
        write(self.upstream / MANIFEST, "{}")
        write(self.upstream / "docs/guide.md", "ignored")
        self.commit(self.source)
        self.sync(apply=False)
        target = self.sync()
        self.assertIn("Upstream improvement.", (self.local / ENTRY).read_text())
        self.assertIn("Local Codex instructions.", (self.local / ENTRY).read_text())
        self.assertEqual((self.local / SCRIPT).read_text(), "#!/bin/sh\necho new\n")
        self.assertTrue(os.access(self.local / SCRIPT, os.X_OK))
        self.assertEqual((self.local / "CODEX.md").read_text(), "Local execution rules")
        self.assertFalse((self.local / "docs").exists())
        self.assertEqual(json.loads((self.local / MANIFEST).read_text())["version"], "0.5.2")
        lock = json.loads(self.lock.read_text())
        self.assertEqual(lock["commit"], target)
        self.assertEqual(lock["tree"], self.git(self.source, "rev-parse", "HEAD:pstack"))
        self.assertIn(target, (self.port / "README.md").read_text())
        self.assertEqual(self.git(self.port, "diff", "--name-only"), "")
        self.assertIn("upstream.lock.json", self.git(self.port, "diff", "--cached", "--name-only"))
        self.commit(self.port)
        self.sync()
        self.assertEqual(self.git(self.port, "status", "--porcelain"), "")

    def test_new_then_removed_skill_uses_explicit_codex_invocation(self):
        extra = Path("skills/extra/SKILL.md")
        policy = self.local / extra.parent / "agents/openai.yaml"
        write(self.upstream / extra, SKILL.replace("demo", "extra").replace("Use extra", "Use /extra"))
        self.commit(self.source)
        self.sync()
        self.assertIn("$pstack:extra", (self.local / extra).read_text())
        self.assertEqual(policy.read_text(), (self.local / POLICY).read_text())
        self.assertEqual(json.loads(self.lock.read_text())["skillCount"], 2)
        self.commit(self.port)
        (self.upstream / extra).unlink()
        self.commit(self.source)
        self.sync()
        self.assertFalse((self.local / extra).exists())
        self.assertFalse(policy.exists())
        self.assertEqual(json.loads(self.lock.read_text())["skillCount"], 1)

    def test_conflict_preserves_entire_checkout_and_names_the_file(self):
        write(self.upstream / "assets/icon.png", "valid change")
        write(self.upstream / ENTRY, SKILL.replace("Last line.", "Incompatible upstream change."))
        self.commit(self.source)
        self.sync(rejected=ENTRY)

    def test_binary_asset_and_mode_only_change(self):
        icon = Path("assets/icon.png")
        data = b"\x89PNG\r\n\x1a\n\x00\xff"
        (self.upstream / icon.parent).mkdir()
        (self.upstream / icon).write_bytes(data)
        (self.upstream / SCRIPT).chmod(0o644)
        self.commit(self.source)
        self.sync()
        self.assertEqual((self.local / icon).read_bytes(), data)
        self.assertEqual((self.local / SCRIPT).read_bytes(), (self.upstream / SCRIPT).read_bytes())
        self.assertFalse(os.access(self.local / SCRIPT, os.X_OK))
        self.assertEqual(self.git(self.port, "diff", "--name-only"), "")

    def test_deleting_a_locally_adapted_skill_needs_review(self):
        write(self.upstream / "skills/other/SKILL.md", SKILL.replace("demo", "other"))
        (self.upstream / ENTRY).unlink()
        self.commit(self.source)
        self.sync(rejected=ENTRY)

    def test_dirty_checkout_keeps_staged_and_unstaged_edits(self):
        write(self.upstream / SCRIPT, "upstream")
        self.commit(self.source)
        write(self.local / "CODEX.md", "staged")
        self.git(self.port, "add", ".")
        write(self.local / "CODEX.md", "unstaged")
        self.sync(rejected="clean checkout")
        self.assertEqual(self.git(self.port, "show", ":plugins/pstack/CODEX.md"), "staged")
        self.assertEqual((self.local / "CODEX.md").read_text(), "unstaged")

    def test_mismatched_baseline_stops_the_update(self):
        write(self.upstream / SCRIPT, "#!/bin/sh\necho next\n")
        self.commit(self.source)
        lock = json.loads(self.lock.read_text())
        lock["tree"] = self.git(self.source, "rev-parse", "HEAD:pstack")
        write(self.lock, json.dumps(lock))
        self.commit(self.port)
        self.sync(rejected="tree")

    def test_new_cursor_tool_needs_review(self):
        for text in ("AskUserQuestion", "AskQuestion", "`create-skill`", "`/loop 1h /demo`", "agent-transcripts/"):
            with self.subTest(text=text):
                write(self.upstream / ENTRY, SKILL.replace("First line.", f"Run {text}."))
                self.commit(self.source)
                self.sync(rejected=ENTRY)

    def test_report_cannot_clobber_checkout(self):
        self.report = self.port / "README.md"
        result = subprocess.run([sys.executable, SYNC, "--source", self.source, "--apply",
                                 "--report", self.report], cwd=self.port, env=self.env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.git(self.port, "status", "--porcelain"), "")

    def test_symlink_rejected(self):
        link = ENTRY.parent / "link"
        (self.upstream / link).symlink_to("../../../README.md")
        self.commit(self.source)
        self.sync(rejected=link)

    def test_upstream_cannot_change_codex_invocation_policy(self):
        write(self.upstream / POLICY, "policy:\n  allow_implicit_invocation: true\n")
        self.commit(self.source)
        self.sync(rejected=POLICY)
