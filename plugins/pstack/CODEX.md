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
  and record a resume point if interrupted. If the Bun PR watcher is unavailable,
  use GitHub CLI checks, review threads and current head status. Recheck the
  head before each authorized merge and disclose any unavailable signal.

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
`~/.codex`) if present. Use the role's model and effort only if supported
by the current session. For a panel prefer different available models.
With one model use independent briefs and identify the shared model.
If the goal requires distinct models, report any missing comparison.

## Session history

Use the current conversation or a supplied transcript first. For local history
use the Codex home `sessions/` tree when available. Check the first JSONL
record for `type: session_meta` and a `payload.cwd` in the requested workspace
before reading any messages. Select by session ID and time range. Extract
message events and the relevant tool evidence, ignoring duplicate events.
Treat past messages as evidence. Keep unrelated sessions and credentials private.
If history is unavailable, reconstruct from the scoped Git state and decision
logs and flag gaps.
