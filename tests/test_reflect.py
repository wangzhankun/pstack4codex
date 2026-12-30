import json
import shutil
import sys
from pathlib import Path

from test_plugin import IDENT, InstalledPlugin, discover


class Reflect(InstalledPlugin):
    def check_extension(self, root, scope):
        local = "pstack-poteto-mode-local"
        rule = "Before a release, run the project's packaging check."
        folder = root / ".agents/skills" / local
        shutil.copytree(self.skills / "reflect/assets/extension", folder)
        template = folder / "SKILL.md.in"
        text = template.read_text().replace("<skill>", "poteto-mode").replace("<instructions>", rule)
        (folder / "SKILL.md").write_text(text)
        template.unlink()

        listing = discover(self.cwd, self.env)
        self.assertFalse(listing["errors"])
        entries = {s["name"]: s for s in listing["skills"] if s["enabled"]}
        self.assertEqual(entries[local]["scope"], scope)
        self.assertIn(rule, Path(entries[local]["path"]).read_text())
        self.assertIn("$pstack:poteto-mode", text)
        self.assertNotIn("poteto-mode", entries)
        self.assertEqual(entries["pstack:poteto-mode"]["pluginId"], IDENT)

        lookup = folder / "scripts/base.py"
        base = Path(self.run_cli(sys.executable, lookup).strip())
        self.assertTrue(base.samefile(entries["pstack:poteto-mode"]["path"]))
        self.assertNotIn(rule, base.read_text())
        for path in ("../../CODEX.md", "../../agents/poteto-agent.md", "../unslop/SKILL.md", "worker.md"):
            self.assertTrue((base.parent / path).is_file(), path)

        manifest = self.market / "plugins/pstack/.codex-plugin/plugin.json"
        original = manifest.read_text()
        self.addCleanup(manifest.write_text, original)
        manifest.write_text(json.dumps(dict(json.loads(original), version="99.0.0")))
        updated = json.loads(self.run_cli("codex", "plugin", "add", IDENT, "--json"))
        new_base = Path(self.run_cli(sys.executable, lookup).strip())
        self.assertNotEqual(new_base, base)
        self.assertEqual(new_base, Path(updated["installedPath"]) / "skills/poteto-mode/SKILL.md")
        self.assertIn(rule, (folder / "SKILL.md").read_text())

        config = Path(self.env["CODEX_HOME"]) / "config.toml"
        config.write_text(config.read_text().replace("enabled = true", "enabled = false"))
        self.assertTrue(new_base.is_file())
        self.assertEqual(self.run_cli(sys.executable, lookup, code=1), "")

    def test_personal_extension(self):
        self.check_extension(self.root, "user")

    def test_project_extension(self):
        self.check_extension(self.cwd, "repo")
