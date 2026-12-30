import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PUBLISH = Path(__file__).resolve().parents[1] / "scripts/sync-upstream/publish.py"
BRANCH = "automation/sync-pstack"


class Publish(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name)
        self.env = dict(HOME=home.name, PATH=f"{home.name}:/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", GITHUB_REPOSITORY="owner/port")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Maintainer")
        self.git("config", "user.email", "maintainer@example.org")
        self.git("commit", "-q", "--allow-empty", "-m", "base")
        self.env["GITHUB_SHA"] = self.git("rev-parse", "HEAD")
        self.git("init", "-q", "--bare", "origin.git")
        self.git("remote", "add", "origin", str(self.root / "origin.git"))
        self.git("push", "-q", "origin", "main")
        self.body = self.root / "body.md"
        self.pr = self.root / "pr.json"
        gh = self.root / "gh"
        gh.write_text("""#!/usr/bin/env python3
import json, pathlib, sys
pr = pathlib.Path('pr.json')
args = sys.argv[1:]
assert args[0] == 'api' and 'repos/owner/port/pulls' in args[1]
if '?' in args[1]:
    assert 'head=owner:automation/sync-pstack' in args[1]
    print(pr.read_text() if pr.exists() else '[]')
else:
    data = json.load(sys.stdin)
    if args[1].endswith('/pulls'):
        assert not pr.exists() and data['base'] == 'main' and data['head'] == 'automation/sync-pstack'
        assert not pathlib.Path('offline').exists()
        data.update(number=7, base={'ref':'main'}, user={'login':'github-actions[bot]'})
    else:
        assert args[1].endswith('/pulls/7') and 'PATCH' in args
        data = dict(json.loads(pr.read_text())[0], **data)
    pr.write_text(json.dumps([data]))
    print(json.dumps({'html_url':'https://example.org/7'}))
""")
        gh.chmod(0o755)
        self.stage("first")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, env=self.env, text=True).strip()

    def stage(self, content):
        plugin = self.root / "plugins/pstack"
        plugin.mkdir(parents=True, exist_ok=True)
        (plugin / "candidate").write_text(content)
        self.git("add", "plugins/pstack/candidate")
        self.body.write_text(f"## Why\n{content}\n")

    def publish(self, ok=True):
        result = subprocess.run([sys.executable, PUBLISH, self.body], cwd=self.root, env=self.env,
                                text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode == 0, ok, result.stderr + result.stdout)

    def remote(self, name=BRANCH):
        return self.git("--git-dir=origin.git", "rev-parse", name)

    def test_retry_lost_pr_creation_then_update_same_pr(self):
        offline = self.root / "offline"
        offline.touch()
        self.publish(ok=False)
        first = self.remote()
        offline.unlink()
        self.publish()
        self.publish()
        self.assertEqual(self.remote(), first)
        self.assertEqual(self.remote(BRANCH + "^{tree}"), self.git("write-tree"))
        self.stage("second")
        self.publish()
        self.assertNotEqual(self.remote(), first)
        self.assertIn("second", json.loads(self.pr.read_text())[0]["body"])
        self.assertEqual(self.remote("main"), self.env["GITHUB_SHA"])

    def test_preserve_human_commit(self):
        self.publish()
        self.git("commit", "-qm", "manual")
        self.git("push", "-qf", "origin", f"HEAD:{BRANCH}")
        self.git("switch", "-q", "--detach", self.env["GITHUB_SHA"])
        self.stage("changed")
        before = self.remote()
        self.publish(ok=False)
        self.assertEqual(self.remote(), before)

    def test_unrelated_upstream_push_does_not_refresh_pending_review(self):
        self.publish()
        first = self.remote()
        before = self.pr.read_bytes()
        (self.root / "upstream.lock.json").write_text('{"commit":"unrelated"}')
        self.git("add", "upstream.lock.json")
        self.body.write_text("Different commit, identical plugin")
        self.publish()
        self.assertEqual(first, self.remote())
        self.assertEqual(before, self.pr.read_bytes())

    def test_preserve_human_pr_edits(self):
        self.publish()
        pr = json.loads(self.pr.read_text())
        pr[0]["body"] += "manual note"
        self.pr.write_text(json.dumps(pr))
        self.stage("changed")
        self.publish(ok=False)
        self.assertEqual(json.loads(self.pr.read_text()), pr)

    def test_lease_blocks_a_concurrent_push(self):
        self.publish()
        self.stage("changed")
        git = self.root / "git"
        git.write_text(f"""#!/bin/sh
if [ "$1" = push ]; then
    /usr/bin/git --git-dir=origin.git update-ref refs/heads/{BRANCH} refs/heads/main
fi
exec /usr/bin/git "$@"
""")
        git.chmod(0o755)
        self.publish(ok=False)
        self.assertEqual(self.remote(), self.env["GITHUB_SHA"])
        self.assertIn("first", self.pr.read_text())

    def test_reuse_branch_after_merge_and_refuse_stale_main(self):
        self.publish()
        self.pr.unlink()
        first = self.remote()
        self.git("push", "-q", "origin", f"{first}:refs/heads/main")
        self.stage("second")
        self.publish(ok=False)
        self.assertFalse(self.pr.exists())
        self.assertEqual(self.remote(), first)
        self.git("switch", "-q", "--detach", "--discard-changes", first)
        self.env["GITHUB_SHA"] = first
        self.stage("second")
        self.publish()
        self.assertEqual(self.remote(BRANCH + "^"), first)
        self.assertIn("second", json.loads(self.pr.read_text())[0]["body"])
