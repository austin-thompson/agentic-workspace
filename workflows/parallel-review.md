# Coordinate parallel review

Agree on scope and authorization. Record the repository, base SHA, target SHA and integration owner. Assign distinct questions such as correctness and test coverage. Read-only reviewers can inspect the same fixed diff. Uncommitted edits require an explicit diff or separate review of the original working tree.

For writers, check `git -C repo/NAME worktree list`. From the workspace root use a fresh label and branch for each writer, replacing the uppercase values.

```bash
git -C repo/NAME worktree add -b review/LABEL ../../worktrees/NAME-LABEL BASE_SHA
```

Share file ownership, acceptance checks and a stop condition. Each writer returns paths, diff, test evidence and blockers. The owner reconciles overlaps, reviews the combined diff and reruns checks. Leave commits, merges and cleanup for explicit authorization. Verify clean status and retained work before removing any worktree.
