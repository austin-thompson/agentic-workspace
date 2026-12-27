---
name: deliver
description: Deliver an approved workspace feature or sequence of phases through implementation, independent review and verified integration with minimal interruptions.
---

Use when the owner requests end-to-end delivery. Identify the target repository, deliverables, acceptance evidence and authorized external actions from the current request. This skill grants no permission. Keep commits, pushes, PRs, merges, installations and user configuration within that scope.

In the workspace, use `ws --json context`, `ws --json commands` and `ws --json handoff ID` to recover context. Substitute `python scripts/ws.py` (`python3` on Linux) at the root if needed. For a local-only request stop after verification and review, leave the diff intact and report the acceptance gate. A task record cannot expand the owner's request.

1. Read the target instructions and current progress. Confirm the Git root, branch, status and base revision, inspect related work and run preflight. Preserve unrelated changes. Record the work and stop condition in a task.
2. Follow the workspace development loop one phase at a time. Define observable outcomes, demonstrate a failing case and make the smallest coherent change. Test actual use, negative cases and recovery. Use explicit paths and disposable fixtures. Record failures and stop after three failed repairs per issue.
3. Apply tiered escalation while executing:
   - **Tier 1 — Decide & proceed:** Routine, reversible details (naming, helper structure, test fixtures, low-priority simplifications, formatting and minor doc alignment). Do not interrupt.
   - **Tier 2 — Proceed & note in closeout:** Low-risk trade-offs, minor copy/UX choices or skipped optional checks that do not alter scope, contracts or risk.
   - **Tier 3 — Pause & bubble up:** Critical or high-impact items—architecture or public API/schema changes, security or trust-boundary shifts, destructive/irreversible actions, meaningful scope or cost changes, missing authorization, unexpected conflicting edits or a blocker after three failed repairs. Present evidence, trade-offs and a recommendation.
4. Run [simplify](../simplify/SKILL.md) across the complete body of work, apply in-scope simplifications and rerun verification. Then obtain independent read-only review following the parallel review workflow. Keep one writer per worktree and one integration owner. Resolve findings, rerun verification and update the task, documentation and durable progress.
5. When authorized, publish only reviewed paths on a feature branch and use GitHub CLI (`gh`) for hosted PR operations (use `ws brief` to format a risk-ranked PR body on non-trivial PRs). Check for an existing PR, confirm the approved target and follow [required merge checks](../../../workflows/execution.md#required-merge-checks) at the exact head (`gh pr checks --watch --required`). Never bypass protections. Merge only with explicit authorization and a matching reviewed head (`gh pr merge --match-head-commit`). Validate the merged revision, post-merge checks and local state before recording acceptance.
6. Follow the [post-merge workflow](../../../workflows/execution.md#after-an-authorized-merge), including review of merged branches for authorized pruning. Report the actual changes, evidence, links, assumptions, skipped checks and remaining limitations using the [delivery closeout format](../../../knowledge/preferences/PREF-001-collaboration.md#communication). On interruption inspect the task and checkpoint, Git and remote state before repeating any effect.
