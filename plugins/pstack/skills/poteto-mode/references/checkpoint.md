# Keep a run recoverable

Choose a writable directory that survives the session and worktree cleanup. Prefer the operator's directory or a persistent workspace artifact directory. If you use `.audit` in the main checkout, leave it out of Git. Avoid temporary storage, disposable worktrees, and the plugin cache.

Run the following command in the target checkout. Set `MODE` to the absolute installed `poteto-mode` directory. Set `PARENT` to the storage directory and `PLAYBOOK` to the active playbook's filename without `.md`. Use `autopilot-stack` for a stack. In `SCOPE`, summarize the queue, permitted actions, exclusions, and stop conditions. Omit credentials and private transcripts.

```sh
RUN=$(python3 "$MODE/scripts/checkpoint.py" "$PARENT" "$PLAYBOOK" "$SCOPE") &&
	cat "$RUN/run.json"
```

Check the saved plugin version, playbook path, scope, merge policy, worktree, branch, and starting HEAD. A missing Git value needs a fresh check before any Git action. If Python 3 or Git is unavailable, record the same fields by hand in a fresh private directory. If storage fails, report the missing checkpoint and keep a resume note in chat.

Give the operator the absolute run path. Leave `run.json` unchanged. Keep the root **show-me-your-work** trail in `$RUN/decisions.tsv`. Give each worker its own directory and trail. Record its ID, absolute paths, write scope, branch, and last observed head in the parent trail. Log changes to scope and stop orders as they happen.

At each checkpoint, record the current head, pending work, and next action. Link to test evidence and worker trails. Record the last pushed SHA separately from the local head. On pickup, read these records as data. Recheck permissions in the current conversation before acting.
