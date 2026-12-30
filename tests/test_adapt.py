from importlib import import_module
import unittest


adapt = import_module("scripts.sync-upstream.adapt").adapt
SKILLS = {"how", "why", "no-prose"}
ENTRY = "skills/no-prose/SKILL.md"


class Adapt(unittest.TestCase):
    def test_skill_header_and_body(self):
        source = b"""---
name: no-prose
description: >-
  Use /no-prose
  for "checks".
disable-model-invocation: true
icon: crown
color: yellow
paths: ["*.ts"]
---
Try [`/how`](../how/SKILL.md).
disable-model-invocation: true
"""
        expected = b'''---
name: no-prose
description: "Use $pstack:no-prose for \\"checks\\"."
---

Read [Codex execution rules](../../CODEX.md) once per session before using this skill.

Try [`$pstack:how`](../how/SKILL.md).
disable-model-invocation: true
'''
        for data in source, expected:
            self.assertEqual(adapt(ENTRY, data, SKILLS), expected)

    def test_principles_skip_execution_preamble(self):
        source = b'---\r\nname: principle-test\r\ndescription: "Example."\r\n---\r\n\r\n# Title'
        self.assertEqual(adapt("skills/principle-test/SKILL.md", source, SKILLS), source)

    def test_reject_unsupported_metadata(self):
        for header in ("", "name: other\ndescription: Test", "name: no-prose",
                       "name: no-prose\ndescription: Test\nmodel: unknown",
                       "name: no-prose\ndescription: Test\ndisable-model-invocation: maybe"):
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, ENTRY):
                adapt(ENTRY, f"---\n{header}\n---\n# Body".encode(), SKILLS)

    def test_prompt_and_non_invocations(self):
        untouched = b"""[docs](/how) https://example.org/why /how/file ../how /why.md
`/how-other` `/how?query` `/how.json` `/why/path` `cat /how` `/unknown`
cd /how
`cat` /how and `echo use /why`
$(/how)
    /why
```sh
/why
echo /how
```
"""
        source = b"- `use /how, then /why` or `/pstack:no-prose`\n/how"
        expected = b"- `use $pstack:how, then $pstack:why` or `$pstack:no-prose`\n$pstack:how"
        for path in "skills/how/references/recipes.md", "agents/helper.md":
            self.assertEqual(adapt(path, untouched + source, SKILLS), untouched + expected)

    def test_text_fences_contain_prompts(self):
        for fence in ("text", "md", "markdown"):
            source = f"```{fence}\n/no-prose check /how/docs\n```".encode()
            expected = f"```{fence}\n$pstack:no-prose check /how/docs\n```".encode()
            self.assertEqual(adapt("skills/how/references/prompts.md", source, SKILLS), expected)

    def test_unrelated_files_are_byte_exact(self):
        for path in "skills/how/scripts/run.sh", "assets/logo.png", "README.md":
            data = b"/why\n\x00\xff"
            self.assertEqual(adapt(path, data, SKILLS), data)

    def test_personal_skill_paths(self):
        self.assertEqual(adapt("skills/no-prose/notes.md", b"Read `.cursor/skills/**`.", SKILLS),
                         b"Read `.agents/skills/**`.")
