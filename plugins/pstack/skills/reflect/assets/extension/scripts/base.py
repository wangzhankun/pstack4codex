import json
import os
import re
import subprocess
import sys
from pathlib import Path


folder = Path(__file__).resolve().parents[1]
match = re.fullmatch(r"pstack-([a-z0-9-]+)-local", folder.name)
if not match:
    sys.exit("Expected an extension named pstack-<skill>-local.")

listing = subprocess.check_output(["codex", "plugin", "list", "--marketplace", "pstack4codex", "--json"])
versions = [p["version"] for p in json.loads(listing)["installed"]
            if p["pluginId"] == "pstack@pstack4codex" and p["enabled"]]
if len(versions) != 1:
    sys.exit("Expected one enabled installation of pstack@pstack4codex.")

home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
base = home / "plugins/cache/pstack4codex/pstack" / versions[0] / "skills" / match[1] / "SKILL.md"
if not base.is_file():
    sys.exit(f"Missing installed skill at {base}")
print(base.resolve())
