### Pause safely

**You own a clean stop. Leave a checkpoint a cold-start agent can resume from.** This is explicit only. On "keep going", "going to bed, keep going", or "don't stop", do not pause.

1. Stop new work and polls. Ask nested workers to stop. Confirm which workers and processes have stopped and flag any possible writers.
2. Preserve the working tree and index. A pause alone grants no permission to commit, push, publish, or discard edits. If the operator requests a checkpoint commit, include only your changes.
3. Update the existing [run checkpoint](../references/checkpoint.md) or create one for the active playbook. Record the hold, dirty paths, verified head, outstanding processes, and the first safe action on resume. Link the evidence. If the checkout is disposable, preserve your own edits in authorized persistent storage and report any work at risk.

**Reply:** where you are in the loop, what's on disk versus still in your head (paths, no diff dumps), the commits you made and whether the tree is clean, and the first action on resume. This is a pause, not a final report.
