# Execute a task

For product and architecture work, consult the [collaboration preferences](../knowledge/preferences/PREF-001-collaboration.md) and [design check](../templates/plan.md). Keep routine work lightweight.

1. Pick a [task](../templates/task.md) in `tasks/`. Set the next action, target repository and observable completion criteria. Mark blocked work with the missing input.
2. For a transfer, read the [portable handoff](../docs/commands.md#portable-handoffs). Verify both Git roots, revisions, staged and unstaged diffs and untracked paths. Confirm who owns the next edit and reproduce a relevant check. For multi-step changes use a [plan](../templates/plan.md). Capture baseline failures.
3. Fetch the default branch (`git fetch origin`) when online and default changes to a new feature branch off `origin/<default>` in every affected repository rather than editing directly on the default branch. Make one reversible change at a time. Test the changed path and a failure case. At each verified milestone, stage explicit paths, inspect the staged diff, verify relevant checks pass and commit locally following [Git commit guidance](../knowledge/preferences/PREF-005-git-commits.md); keep pushes, PRs, merges and history rewrites opt-in. Before closing a feature or PR, run deterministic lint/type checks (`ws lint`, `ws types`), then run [simplify](../.agents/skills/simplify/SKILL.md) across the complete body of work and re-verify. Review staged, unstaged and untracked paths in each affected repository.
4. Record results against each criterion. Close the task or write a [handoff](../templates/handoff.md). Promote lasting insights to the [index](../knowledge/index.md).

## Close the work

Keep product status in the project's `ROADMAP.md` and product backlog in the project's own tracker (such as GitHub Issues). Once a workspace task is complete, mark it `Status: complete` and add an `Evidence:` line with the outcome or PR link. Include the repository and delivered revision when available. Keep unresolved risks and any decision worth revisiting. Drop superseded instructions and repeated logs. **Hard rule:** delete closed product-specific tasks from workspace `tasks/` upon completion—Git history is the archive.

Keep one current `tasks/ID-handoff.md` per active workstream. Update it in place. At completion, carry open risks into the task and move any next action to its active owner. Retire the old handoff after checking inbound links and preserving unpublished material. Obtain approval for deletion. Git retains committed history.

Use `Review by: YYYY-MM-DD` on its own line for time-sensitive tasks and planning notes. Reassess overdue records against the authoritative source before updating or retiring them.

For periodic checks across projects, use the [housekeeping guide](housekeeping.md).

## Hobglobin T5 pilot (optional local verification)

During the `v0.6.0` live validation pilot across `osrs-market-suite`, `hobglobin` and `agentic-workspace`, if `hobglobin` is installed locally (`python scripts/hobglobin_pilot.py --pilot-install`), agents should run `hobglobin check --jobs 4` (or `--shadow` for shadow evaluation) alongside authoritative native verification and record completed tasks via `hobglobin --pilot-log-task`. Native checks remain authoritative throughout the pilot; review results every 10 tasks with `hobglobin --pilot-report`.

## Required merge checks

Before an authorized merge, run `ws guard --merge [--repo PATH]` to verify a clean feature branch and fresh local verification receipts on the exact 40-character `HEAD` revision, then check the live rules for the PR's target branch, including applicable rulesets and branch protection. Verify that every required status check has passed or otherwise satisfied the rule (for example, `gh pr checks --watch --required`) and that the PR meets the other merge requirements. A queued or running optional check does not delay the merge. Default to squash merging with a curated commit message per [Git commit guidance](../knowledge/preferences/PREF-005-git-commits.md) using the full 40-character `--match-head-commit` SHA emitted by `ws guard --merge`.

## After an authorized merge

1. Fetch the target branch with pruning (`git fetch --prune origin`, or enable `git config fetch.prune true` via `scripts/bootstrap.py` / `scripts/project_bootstrap.py`) and confirm the merge revision and hosted checks. Inspect status and worktrees in each affected repository.
2. Fast-forward a clean local default branch when safe. Preserve divergent commits, staged edits and untracked files. If the checkout is dirty, compare individual paths against the merge before proposing reconciliation.
3. Run [doctor](../docs/commands.md#maintenance-warnings). Verify each temporary worktree's owner, ancestry, tracked, untracked and ignored contents. Remove finished worktrees only with authorization. Never force removal.
4. [Prune merged branches](#prune-merged-branches). Report removed branches, remaining local changes, skipped checks and any cleanup needing consent.

## Prune merged branches

When a PR closes, whether merged or closed without merging, fetch the affected repository's default branch and review its short-lived local branches. Confirm the work is finished. Keep default, protected, long-lived, archive and backup branches. Skip branches checked out in any worktree or still needed by another task or PR.

For each remaining candidate, verify its current tip with `git merge-base --is-ancestor refs/heads/BRANCH refs/remotes/REMOTE/DEFAULT`. Exit code 0 qualifies for deletion with `git branch -d -- BRANCH`.

For squash or rebase merges where ancestry fails, prune the local branch only after verifying both `gh pr view` reports `state: MERGED` and `headRefOid` matches the exact local `git rev-parse refs/heads/BRANCH` (confirming no unpushed local commits exist). Recheck the tip before deleting. If offline, unverified, or uncertain, leave the branch for manual review and never force-delete an unverified branch. Report deleted branches and any candidates kept for review.

Remote branch deletion requires separate explicit authorization. Verify the live remote tip matches the merged head and passes the same ancestry check against the refreshed default branch. Require an explicit expected-SHA lease for that branch so a concurrent push stops deletion. If any check fails, preserve the branch and report why.
