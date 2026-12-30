### Worktree cleanup

1. Record `df -h /`, then run `scripts/worktree-audit.sh [-b <pr-base-ref>] [repo-path]` with Bash, Git and Python 3. Pass `-b origin/<branch>` when PRs target a different branch than the default. The script fetches that base and gets worktree paths from Git. It reads PRs through Origin or GitHub CLI and checks local Codex session headers.
2. Check the audit exit status and warnings. Stop on failure. Hold rows with `unknown` data until you verify the missing evidence. A dash in `PR` means the query found no open PR for this branch. Even a `safe` row requires authorization. Check every candidate against pinned and active chats using the sidebar or the user's list. The metadata scan misses chats started elsewhere.
3. Verify usage before deleting. For every `verify-recent-chat` row, or anything you doubt, fan subagents out to read the transcripts and report whether the chat is pinned or ongoing and which worktrees it touches (principle-guard-the-context-window, transcripts are bulk). A pinned chat spawns arena and repro trees into sibling worktrees via background subagents, and those are in use even when their names never hit the sidebar. Pick each subagent's reasoning level for the job, per the Subagents section.
4. Hold tracked edits, untracked files, unknown status and active worktrees. Check ignored files for local data and check detached commits for reachability. Report anything at risk and resolve ownership before removal.
5. For each authorized, clean, inactive worktree, run `git worktree remove <path>`. If Git refuses, inspect the reason and preserve the directory. Recheck `df -h /` and the worktree list.
6. Limit cleanup to requested worktrees. Include other disk usage in the report only when relevant.

This is the one playbook that deletes user state with no code review to catch a slip, so the gates above are the review.

**Reply:** `df -h /` before and after with space reclaimed, the worktrees pruned, and a one-line reason for each held back (in-use by which chat, or uncommitted work).
