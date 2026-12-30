"""Run with python3 -B tests/replay_upstream.py [local cursor/plugins Git repository]."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_plugin import PLUGIN, REPO


LEAN = "4d5593ed7f5d978ab643800443aad3d8c131d289"
PROSE = "eb55343ae3a4756eb49fee9367d1e870992414b4"
SKILL = "aa9d1dfec8a1e0a24e6cd71fb4f85d8ce66e75cb"
OTHER = "af458a9b16b38f5777f6961c27cd628910380dfa"
SOURCE = Path(sys.argv.pop()).resolve() if len(sys.argv) == 2 else None


class History(unittest.TestCase):
    def test_upstream_history(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        source = SOURCE or root / "upstream"
        if not SOURCE:
            subprocess.run(["git", "init", "--bare", "-q", source], check=True)
            subprocess.run(["git", "-C", source, "fetch", "--quiet", "--no-tags", "--depth=1",
                            "--filter=blob:none", "https://github.com/cursor/plugins.git", LEAN],
                           check=True)
            subprocess.run(["git", "-C", source, "remote", "add", "origin",
                            "https://github.com/cursor/plugins.git"], check=True)
            subprocess.run(["git", "-C", source, "config", "remote.origin.promisor", "true"], check=True)

        def original(path):
            return subprocess.check_output(["git", "-C", source, "show", f"{LEAN}:pstack/{path}"])

        port = root / "port"
        plugin = port / "plugins/pstack"
        shutil.copytree(PLUGIN, plugin, ignore=shutil.ignore_patterns("node_modules", "no-prose"))
        shutil.copyfile(REPO / "README.md", port / "README.md")
        lock = port / "upstream.lock.json"
        seed = json.loads((REPO / lock.name).read_text())
        seed.update(commit=LEAN, tree="e7c3c1d3bd62fd84ffa7ffdbe91fa0f4983425ac",
                    upstreamVersion="0.15.49", skillCount=59)
        lock.write_text(json.dumps(seed))

        skill = "skills/statechart/SKILL.md"
        guide = "skills/statechart/references/render.md"
        local = original(skill).replace(b"disable-model-invocation: true\n", b"")
        local = local.replace(b"Use for /statechart.", b"Use for $pstack:statechart.")
        local = local.replace(b"# Statechart", b"Read [Codex execution rules](../../CODEX.md) once per session "
                              b"before using this skill.\n\nLocal Codex setup.\n\n# Statechart")
        (plugin / skill).write_bytes(local)
        (plugin / guide).write_bytes(original(guide))

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=port, text=True).strip()

        def commit():
            git("-c", "user.name=Replay", "-c", "user.email=replay@example.org", "commit", "-qm", "baseline")

        def sync(target, success=True):
            args = [sys.executable, "-B", REPO / "scripts/sync-upstream/sync.py", "--target", target, "--apply"]
            if SOURCE:
                args += ["--source", source]
            result = subprocess.run(args, cwd=port, capture_output=True, text=True, timeout=120)
            print(target, result.stdout, flush=True)
            self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
            return result.stdout

        git("init", "-q", "-b", "main")
        git("add", ".")
        commit()
        sync(PROSE)
        self.assertIn("Draw how a TLA+ system moves", (plugin / skill).read_text())
        self.assertIn("Local Codex setup.", (plugin / skill).read_text())
        self.assertIn("$pstack:statechart", (plugin / skill).read_text())
        self.assertEqual(git("hash-object", plugin / guide), "e7174ac7f68659caa1a0934010e4185d2f8af257")
        self.assertEqual(json.loads(lock.read_text())["commit"], PROSE)
        commit()
        sync(PROSE)
        self.assertFalse(git("status", "--porcelain"))
        self.assertIn("poteto-help/SKILL.md", sync(SKILL, success=False))
        self.assertFalse(git("status", "--porcelain"))
        self.assertFalse((plugin / "skills/no-prose").exists())

        seed.update(commit=SKILL, tree="defc4895e1ba72b7192d051a9560ee9d0c6ad363",
                    upstreamVersion="0.15.51", skillCount=60)
        lock.write_text(json.dumps(seed))
        git("add", lock)
        commit()
        sync(OTHER)
        self.assertFalse(git("status", "--porcelain"))


if __name__ == "__main__":
    unittest.main()
