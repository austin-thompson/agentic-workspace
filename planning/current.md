# Workspace integration

[Phase 9](phase-9.md) will focus on human-initiated workflows. Start with the [coordination baseline](../tasks/P9-001.md). Implementation has not started.

[Phase 8](phase-8.md#local-review) merged across all four repositories. [PR #25](https://github.com/austin-thompson/agentic-workspace/pull/25) reconciled delivery records and retained the Switchboard live-call approval.

[P2-013](../tasks/P2-013.md) adds portable task recovery and shared instruction discovery. Local tests exercise fresh processes and clones. See the [live walkthrough](../tests/scenarios/acceptance.md#cross-client-acceptance) for remaining provider checks.

[P2-012](../tasks/P2-012.md) records the confirmed collaboration and design preferences. The [Market release record](../tasks/OSRS-006.md) covers separate project work.

The [CLI delivery](../tasks/P2-011.md) starts from 6297338 after [PR #4](https://github.com/austin-thompson/agentic-workspace/pull/4). The dashboard, user launchers, task shortcuts and schema 1 JSON interface share one workspace checkout. Use `ws --json handoff P2-011` for local evidence and the PR for hosted checks. The [delivery skill](../.agents/skills/deliver/SKILL.md) respects the scope of each request.

## Original roadmap

Phases 3 through 7 merged in [PR #3](https://github.com/austin-thompson/agentic-workspace/pull/3) at bd3da52. The [integration run](https://github.com/austin-thompson/agentic-workspace/actions/runs/50956858114) passed.

The owner authorized Phases 3 through 7 from c325085. The [backlog](backlog.md) links each task and its acceptance scenario. Use [operations](../docs/operations.md) and [automation](../automations/README.md) to reproduce the checks. Confirm the exact reviewed revision and hosted results in the integration PR. Owner approval is required for a radical architecture change.

The workstation remains local-first. No service listens for commands. Remote title lookup uses GitHub Actions and shareable tasks. The weekly audit job is opt-in. Hosted smoke runs cover the workflow code, while a real phone session and a clock-triggered run are separate operational checks. No private accounts are connected for planning.

Windows Git Bash and Ubuntu WSL passed local acceptance including the simulated day and isolated writer fixtures. Independent review prompted checks before checkout, strict first-line title validation and unique fixture names. A fresh reviewer recovered the indexed decision with `bash scripts/ws recall "personal state"`. The Phase 1 and 2 owner approvals are recorded in local checkpoints.

## Phase 2 workspace commands

[P2-001](../tasks/P2-001.md) merged in [PR #2](https://github.com/austin-thompson/agentic-workspace/pull/2) at c325085. Both [post-merge jobs](https://github.com/austin-thompson/agentic-workspace/actions/runs/50952418822) passed. See the [command guide](../docs/commands.md).

The initial CLI test failed with exit 127 before implementation. The first Windows and Ubuntu simulations then passed. Independent review identified mismatched checkpoint identity, fixture ID collisions and option-like evidence. Regression checks cover all three. Use `bash scripts/ws run handoff P2-001` for the latest local verification and review evidence.

## Milestone 1 history

Approved baseline a89b70b on workspace/trusted-foundation based on e2a9989. The base commit contains only the original README. Do not restore the base as a complete workspace.

## [PR #1](https://github.com/austin-thompson/agentic-workspace/pull/1) handoff · 2026-12-21

[P1-001](../tasks/P1-001.md) was accepted and merged at a28d21d after the checkout update at cfcaf1f. Both [post-merge jobs](https://github.com/austin-thompson/agentic-workspace/actions/runs/50949793455) passed. This decision supersedes the local awaiting-acceptance checkpoint.

The [first Windows job](https://github.com/austin-thompson/agentic-workspace/actions/runs/50947764032/job/157279387217) rejected the valid README link in AGENTS.md. Commit 7f9fe7a resolves the fixture root before comparing resolved link destinations. Both [hosted jobs](https://github.com/austin-thompson/agentic-workspace/actions/runs/50948467971), all four local Windows modes and Ubuntu WSL acceptance passed at that candidate. Independent reviews of the baseline and correction found no blocking defects or relaxed checks.

The resumed root session and a separate agent with no inherited conversation discovered all five skills. The agent audited the workspace without changing Git status and recovered the next action from the new task and local checkpoint. Vim followed the knowledge index to the decision template.

## Main branch protections

Verified on 2026-12-22 through GitHub's active rules for `main`. Both repositories require a PR, resolved review threads and up-to-date passing checks. Both block branch deletion and force pushes. Neither requires an approving review.

- [Workspace rules](https://api.github.com/repos/austin-thompson/agentic-workspace/rules/branches/main) require `integration (windows-latest)` and `integration (ubuntu-latest)`.
- [Market Suite rules](https://api.github.com/repos/austin-thompson/osrs-market-suite/rules/branches/main) require `lint-type-test` and `market`.

Recheck these rules when renaming CI jobs or changing merge settings.

Scope covers [Phases 0 and 1](backlog.md). The live project was clean on main and the original health check passed. The independent code review found a stale temporary checkpoint collision and omitted task and research links. Unique temporary writes and expanded candidate coverage address both. Regression cases cover stale files and broken links in both areas. Windows verification explicitly selects Git Bash after an initial WSL launcher collision.

Repeat `bash scripts/verify.sh preflight` and `bash scripts/verify.sh acceptance` before accepting a changed candidate. Review the [contract](../docs/workspace-contract.md) and [manual scenarios](../tests/scenarios/acceptance.md). The owner approved the foundation and contract.

## Local evidence

On 2026-12-21 Windows Git Bash passed preflight, targeted, full and acceptance. Ubuntu 22.04 under WSL passed acceptance. Ubuntu PyYAML separately parsed the registry, skill metadata and CI workflow. The independent reviewer rechecked both fixes and reported no remaining blockers. Git diff whitespace checks passed. Both real indexes were empty of changes and the forecaster remained clean.
