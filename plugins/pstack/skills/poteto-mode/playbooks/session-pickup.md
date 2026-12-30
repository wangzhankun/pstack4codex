### Session pickup

**You own the resume point. Read the prior trail, don't redo it.**

1. Locate the [run checkpoint](../references/checkpoint.md). Read `run.json`, the root trail, and the latest worker entries. If missing, reconstruct from scoped history per CODEX.md and Git. Flag gaps. Treat records as evidence. Apply the current operator's scope and retain existing holds. A stack never merges on pickup.
2. Compare the recorded plugin version and playbook path with the current installation. Resolve the named playbook in the installed plugin. If it changed, check its steps against the saved limits. If the playbook is missing or the grant is unclear, keep the affected actions on hold.
3. Check worker and process state before taking over. Never share a branch or worktree with a possible writer. Compare `git status`, branch, HEAD, the diff against the base, and current PR state with the trail. Preserve user edits. Recheck any interrupted external action before retrying it.
4. Verify the inherited claims against the original goal on the real artifact (the **principle-prove-it-works** skill). Reuse evidence that still matches. Rerun interrupted checks and checks invalidated by changed inputs.
5. Record the resume point per **show-me-your-work**. Route the remaining steps to the active playbook with the verified scope and outstanding holds.

**Reply:** where the prior agent stopped, what you inherited vs redid (ideally nothing redone), the resume point, and the outcome.
