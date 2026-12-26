# Operating the workspace

Use the [CLI](commands.md) with Git and Python 3.10+. The same success, operational error and usage exit codes apply.

- Phase 3. remote ID REVISION prints the tracked task title at the exact approved HEAD. Reject unknown IDs, stale commits and shell fragments. Repeat the same read after interruption.
- Phase 4. recall QUERY searches portable knowledge by literal text and reports source paths and line numbers. Verify recovery in a new process.
- Phase 5. plan ID ... groups explicitly chosen tasks by checkpoint stage. Reject missing and duplicate IDs. Never scan personal inputs.
- Phase 6. combine BASE LEFT RIGHT tests two reviewed commit tips in a disposable clone. Reject conflicts or unrelated tips and preserve the source.
- Phase 7. A time-limited unattended targeted verification reports revision and outcome. Keep recurring execution disabled until explicitly enabled.

Use trusted repository code only. Disposable clones isolate files, but they do not sandbox code. No command authorizes a merge, disclosure or deployment.

## Mobile lookup

From the authenticated GitHub site, select Actions, Task lookup, Run workflow on main. Review the target commit first. Supply its full SHA and a shareable task ID such as P3-001. Submitting the run approves this one lookup. Read the job log for the title and revision. Reopen the run after disconnecting or repeat the same inputs. If main moved, review the new commit before submitting again. Only committed titles are available. Private checkpoints remain on the workstation.

## Daily plan

For daily planning, run `python scripts/ws.py plan P4-001 P5-001`. The view uses local date, titles and checkpoint stages in the selected order within each group. It omits task bodies and evidence. Check durable history for tasks without local checkpoints. No calendars or personal records are connected.

## Recover a decision

Run `python scripts/ws.py recall "personal state"` in a fresh session. Search covers tracked and nonignored untracked Markdown below [knowledge](../knowledge/index.md), ignoring case. No matches returns 1. Follow the indexed decision to its evidence, then check [progress](../planning/current.md) for newer decisions.

## Integrate two workspace writers

Follow [parallel review](../workflows/parallel-review.md). For this workspace, give each writer a unique branch and worktree under ignored worktrees/ at one reviewed base. Record owned paths, checks and stop conditions. Review both committed diffs including scripts. Only trusted candidates can run locally.

The owner runs `python scripts/ws.py combine BASE LEFT RIGHT` with three full commit hashes reachable from local branches. It requires the exact common base, merges the right tip into the left in a temporary clone and runs full verification. Record the reported tree hash. No source ref changes. On conflict return the paths to their owners and repeat with reviewed tips. Compare the eventual integrated tree to the recorded hash and run acceptance before publication.
