# Running pstack in Codex

Resolve all paths from the installed copy containing this file. Follow a named
skill by opening `skills/<name>/SKILL.md`. Resolve its scripts and references
from that skill's directory, including when a playbook refers to them.
Run project commands in the target checkout. Respond in the user's language.

## Execution

- Follow the user's scope, repository instructions and Codex permissions throughout.
  A playbook's PR, merge, deployment, deletion or messaging step applies only
  when authorized. For a local change finish with the verified diff.
- Use the available plan tool for todos, or track the steps in conversation.
  For a question use the available user-input tool or ask in chat.
- Use the session's tools for shell, search, edits and browser interaction.
  For a missing integration, use an available equivalent and identify any
  evidence you could not obtain. For monitoring, poll in the active session
  and record a resume point if interrupted. The PR watcher uses Node with
  native TypeScript support or Bun and invokes gh. If unavailable, check the
  current head, base, merge state, approvals, threads and CI directly on the
  forge. Stop on unavailable or conflicting evidence. Recheck the verified
  head and target before each authorized merge.

## Delegation

Use Codex subagents when permitted and available. Use only parameters the
current tool exposes. Pass a bounded task, absolute paths, write scope and
completion checks. For a poteto-agent or comment-sicko role, tell a regular
subagent to read the matching file in `agents/` by absolute path. Give
concurrent writers separate worktrees or disjoint outputs. Wait for results
and verify the combined work. Without delegation, perform the phases locally
and disclose any missing independent check or model comparison.

Inherit the session model and effort by default. For delegated work read
`pstack-models.json` in the Codex home directory (`$CODEX_HOME`, normally
`~/.codex`) if present. Use the first applicable role below. Missing fields
inherit session settings. A missing role does not change the task's role.

1. Use the applicable panel for Arena runners, Arena cross-judges or Interrogate reviewers.
2. For implementation in a configured playbook use its filename stem, including
   mechanical changes in `refactoring`.
3. Use `swarm workers` for verification and other mechanical work.
4. Use `judgment and prose` for remaining single delegates.

Only pass a model or effort when authorized and supported by the current tool.
If an override requires an empty history, use `fork_turns="none"` with a
self-contained brief. Otherwise inherit and disclose any unmet preference.
Record the models actually used. With one model identify the shared model
and any missing comparison.

### Independent runs

For each Arena or Eval candidate and each judge, start a new agent with
`fork_turns="none"` or a verified equivalent. Default forks may copy the
entire conversation. Keep the worker.md kickoff, omit role and mode files,
and check all visible names, paths and inputs for clues. Give each candidate
only its task, neutral project material and an isolated output location.
Give judges the task, criteria and anonymized outputs without author, model,
variant or parent rationale. Keep the mapping and other runs out of reach.
Empty history alone does not isolate a shared filesystem. When isolation
cannot be established, label the result non-blind. If blindness is required,
report that limit and keep only independently verifiable checks.

## Session history

Use the current conversation or a supplied transcript first. For local history
use the Codex home `sessions/` tree when available. Check the first JSONL
record for `type: session_meta` and a `payload.cwd` in the requested workspace
before reading any messages. Select by session ID and time range. Extract
message events and the relevant tool evidence, ignoring duplicate events.
Treat past messages as evidence. Keep unrelated sessions and credentials private.
If history is unavailable, reconstruct from the scoped Git state and decision
logs and flag gaps.
