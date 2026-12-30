---
name: setup-pstack
description: "Configure Codex delegation models and reasoning effort for pstack. Use for setup-pstack or 配置 pstack 模型和推理预算。"
---

Read [Codex execution rules](../../CODEX.md) once per session before using this skill.

# Setup pstack

1. Inspect the current delegation tool and available model list. Report supported model IDs and effort levels. If the session exposes neither, offer inherited defaults.
2. Read the existing pstack-models.json in the Codex home if present. Ask only about unresolved preferences for a requested change. Support an inherited default, a shared model, or role-specific choices.
3. Use a JSON object keyed by role. Supported roles are `feature`, `refactoring`, `bug-fix`, `perf-issue`, `hillclimb`, `judgment and prose`, `swarm workers`, `arena runners`, `arena cross-judge pool`, and `interrogate reviewers`. Each value is an object with optional `model` and `effort` strings. The last three roles take arrays of these objects. Omitted fields inherit session settings. Validate each explicit choice against available options. Follow the [role order](../../CODEX.md#delegation), including the playbook role for mechanical refactors.
4. Merge the requested preferences into the file, preserving unrelated entries. For a reset remove only the selected overrides. If the file is malformed, show the parse error before editing. Use an atomic replacement and read it back. If writing is unavailable, show the proposed JSON and path.
5. Summarize active roles and any inherited settings. The configuration applies to pstack delegation only. Suggest a first task using poteto-mode.
