import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import unittest


REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins/pstack"
MARKET = "pstack4codex"
IDENT = "pstack@" + MARKET
LOCK = json.loads((REPO / "upstream.lock.json").read_text())


def discover(cwd, env):
    with subprocess.Popen(["codex", "app-server", "--stdio"], cwd=cwd, env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True) as server:
        timeout = threading.Timer(20, server.kill)
        timeout.start()
        try:
            def rpc(method, params, seq=None):
                request = {"method": method, "params": params}
                if seq is not None:
                    request["id"] = seq
                server.stdin.write(json.dumps(request) + "\n")
                server.stdin.flush()
                if seq is None:
                    return
                for line in server.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == seq:
                        if "error" in reply:
                            raise RuntimeError(reply["error"])
                        return reply["result"]
                raise RuntimeError(f"No reply for {method}")

            rpc("initialize", {"clientInfo": {"name": "pstack_check", "version": "1.0.0"}}, 1)
            rpc("initialized", {})
            return rpc("skills/list", {"cwds": [str(cwd)], "forceReload": True}, 2)["data"][0]
        finally:
            server.stdin.close()
            server.wait()
            timeout.cancel()


class InstalledPlugin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        market = tempfile.TemporaryDirectory()
        cls.addClassCleanup(market.cleanup)
        cls.market = Path(market.name).resolve()
        shutil.copytree(REPO / ".agents/plugins", cls.market / ".agents/plugins")
        shutil.copytree(PLUGIN, cls.market / "plugins/pstack",
                        ignore=shutil.ignore_patterns("node_modules", "__pycache__"))

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name).resolve()
        self.cwd = self.root / "project"
        self.cwd.mkdir()
        config = self.root / "codex"
        config.mkdir()
        self.env = dict(PATH=os.environ["PATH"], HOME=str(self.root), CODEX_HOME=str(config),
                        XDG_CACHE_HOME=str(self.root / "cache"), LANG="C.UTF-8")
        self.run_cli("codex", "plugin", "marketplace", "add", self.market)
        self.installed = Path(json.loads(self.run_cli("codex", "plugin", "add", IDENT, "--json"))["installedPath"])
        self.assertTrue(self.installed.resolve().is_relative_to(config))
        self.skills = self.installed / "skills"
        self.mode = self.skills / "poteto-mode"

    def run_cli(self, *args, code=0):
        result = subprocess.run(args, env=self.env, cwd=self.cwd, capture_output=True, text=True, timeout=25)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return result.stdout


class Plugin(InstalledPlugin):
    def test_install_discover_and_remove(self):
        def active():
            listing = self.run_cli("codex", "plugin", "list", "--marketplace", MARKET, "--json")
            return [item["version"] for item in json.loads(listing)["installed"]
                    if item["pluginId"] == IDENT and item["enabled"]]

        self.run_cli("codex", "plugin", "add", IDENT)
        manifest = json.loads((self.installed / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(active(), [manifest["version"]])
        self.assertTrue((self.installed / manifest["interface"]["logo"]).is_file())
        expected = {"pstack:" + f.parent.name for f in (PLUGIN / "skills").glob("*/SKILL.md")}
        self.assertEqual(len(expected), LOCK["skillCount"])
        data = discover(self.cwd, self.env)
        self.assertEqual(data["errors"], [])
        entries = [s for s in data["skills"] if s.get("pluginId") == IDENT and s["enabled"]]
        self.assertCountEqual([s["name"] for s in entries], expected)
        implicit = []
        for entry in entries:
            path = Path(entry["path"])
            self.assertTrue(path.is_relative_to(self.skills))
            self.assertTrue(entry["description"].strip())
            policy = path.parent / "agents/openai.yaml"
            if not policy.exists() or not re.search(r"(?m)^\s*allow_implicit_invocation:\s*false\s*$", policy.read_text()):
                implicit.append(entry["name"])
        self.assertEqual(implicit, ["pstack:setup-pstack"])
        self.run_cli("codex", "plugin", "remove", IDENT)
        self.assertFalse(active())
        self.assertFalse(any(s.get("pluginId") == IDENT for s in discover(self.cwd, self.env)["skills"]))
        self.run_cli("codex", "plugin", "marketplace", "remove", MARKET)

    def test_default_prompts_select_packaged_skills(self):
        manifest = json.loads((self.installed / ".codex-plugin/plugin.json").read_text())
        self.assertTrue(manifest.get("author", {}).get("name"))
        for prompt in manifest["interface"]["defaultPrompt"]:
            self.assertRegex(prompt, r"^\$pstack:[a-z0-9-]+ ")
            name = prompt.split()[0].split(":")[1]
            self.assertTrue((self.skills / name / "SKILL.md").is_file())

    def test_installed_paths(self):
        role = self.installed / "agents/poteto-agent.md"
        fallback = re.search(r"If the path is missing, resolve (\S+)", role.read_text())
        self.assertIsNotNone(fallback)
        self.assertTrue((role.parent / fallback[1]).samefile(self.mode / "SKILL.md"))
        plays = (self.mode / "SKILL.md").read_text().strip().splitlines()[-1].rstrip(".").split(", ")
        self.assertEqual(len(plays), LOCK["playbookCount"])
        self.assertCountEqual([name.lower().replace(" ", "-") for name in plays],
                              [p.stem for p in (self.mode / "playbooks").glob("*.md")])
        for page in self.installed.rglob("*.md"):
            body = page.read_text()
            for name in re.findall(r"\$pstack:([a-z0-9-]+)", body):
                self.assertTrue((self.skills / name / "SKILL.md").is_file(), (page, name))
            for target in re.findall(r"\]\(([^)\s]+)\)", body):
                if not re.match(r"^([a-zA-Z]+:|#)", target):
                    self.assertTrue((page.parent / target.split("#")[0]).exists(), (page, target))
            if page.parent.name == "playbooks":
                for ref in re.findall(r"\x60((?:\.\./)?(?:playbooks|references|scripts)/[\w./-]+)", body):
                    self.assertTrue((self.mode / ref).exists(), (page, ref))

    def test_codex_workflow_contracts(self):
        rules = (self.installed / "CODEX.md").read_text()
        self.assertIn('fork_turns="none"', rules)
        for path in [self.skills / "arena/SKILL.md", self.mode / "playbooks/eval.md", self.mode / "SKILL.md"]:
            self.assertIn("CODEX.md#independent-runs", path.read_text(), path)
        self.assertNotRegex((self.mode / "worker.md").read_text().lower(),
                            r"eval|test|judge|experiment|rubric|score|compare|benchmark|candidate|arena")
        automate = (self.skills / "automate-me/SKILL.md").read_text()
        self.assertNotRegex(automate, r"allow_multiple|create-skill|/<handle>-mode`")
        self.assertIn("$<handle>-mode", automate)
        self.assertIn("skill-creator", automate)

    def test_watcher_without_bun_network_or_writable_plugin(self):
        tools = self.root / "bin"
        tools.mkdir()
        for name in ("node", "dirname"):
            (tools / name).symlink_to(shutil.which(name))
        self.env["PATH"] = str(tools)
        scripts = self.mode / "scripts"
        watcher = scripts / "watch-pr/watch-pr"
        scripts.chmod(0o555)
        try:
            self.assertIn("--queued-stack", self.run_cli(watcher, "--help"))
            self.run_cli(watcher, "--interval", "0", code=64)
            self.assertFalse((scripts / "node_modules").exists())
        finally:
            scripts.chmod(0o755)

    def test_watcher_cli_with_github_responses(self):
        gh = self.root / "gh"
        gh.write_text("""#!/bin/sh
case "$1 $2" in
  'pr view') echo "$PR" ;;
  'pr checks') echo '[{"bucket":"pass","name":"ci","state":"SUCCESS","description":"","link":"","workflow":""}]' ;;
  'api graphql') echo '{"data":{"repository":{"pullRequest":{
    "reviewThreads":{"nodes":[],"pageInfo":{"hasNextPage":false,"endCursor":null}},
    "commits":{"nodes":[{"commit":{"oid":"head","statusCheckRollup":{"state":"SUCCESS"}}}]}
  }}}}' ;;
  *) exit 1 ;;
esac
""")
        gh.chmod(0o755)
        self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]
        command = [self.mode / "scripts/watch-pr/watch-pr", "--owner", "org", "--repo", "app",
                   "--pr", "1", "--max-query-errors", "1", "--timeout", "1", "--interval", "0.1"]
        clean = dict(mergeable="MERGEABLE", mergeStateStatus="CLEAN", reviewDecision="APPROVED",
                     headRefOid="head", headRefName="topic", baseRefName="main", state="OPEN",
                     mergedAt=None, isDraft=False)
        queue = ["--queued-stack", "--trunk", "main", "--stack-prs", "1"]
        merged = dict(state="MERGED", mergedAt="2026-01-01T00:00:00Z")
        for options, change, kind, code in [
            ([], {}, "READY", 0),
            ([], dict(mergeStateStatus="BLOCKED", reviewDecision="REVIEW_REQUIRED"), "BLOCKER", 6),
            ([], dict(mergeStateStatus="BEHIND"), "BLOCKER", 6),
            ([], dict(mergeStateStatus="UNKNOWN", mergeable="UNKNOWN"), "BLOCKER", 6),
            (queue, merged, "COMPLETE", 0),
            (queue, dict(merged, baseRefName="parent"), "BLOCKER", 6),
        ]:
            with self.subTest(change=change):
                self.env["PR"] = json.dumps({**clean, **change})
                output = self.run_cli(*command, *options, code=code)
                verdict = json.loads(output.splitlines()[-1])
                self.assertEqual(verdict["kind"], kind)
                self.assertTrue(verdict["terminal"])
                if kind == "READY":
                    proof = verdict["scope"]["pr"]["proof"]
                    self.assertEqual((proof["headRefOid"], proof["baseRefName"]), ("head", "main"))
