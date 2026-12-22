# Milestone 1 review checkpoint

Approved baseline a89b70b on workspace/trusted-foundation based on e2a9989. The base commit contains only the original README. Do not restore the base as a complete workspace.

## [PR #1](https://github.com/austin-thompson/agentic-workspace/pull/1) handoff · 2026-12-21

[P1-001](../tasks/P1-001.md) stops before merge. Check the latest head and checks on the PR after any documentation push. Human approval is still required.

The [first Windows job](https://github.com/austin-thompson/agentic-workspace/actions/runs/50947764032/job/157279387217) rejected the valid README link in AGENTS.md. Commit 7f9fe7a resolves the fixture root before comparing resolved link destinations. Both [hosted jobs](https://github.com/austin-thompson/agentic-workspace/actions/runs/50948467971), all four local Windows modes and Ubuntu WSL acceptance passed at that candidate. Independent reviews of the baseline and correction found no blocking defects or relaxed checks.

The resumed root session and a separate agent with no inherited conversation discovered all five skills. The agent audited the workspace without changing Git status and recovered the next action from the new task and local checkpoint. Vim followed the knowledge index to the decision template.

Main protections remain unverified and unchanged. The authenticated owner has admin rights, but the connector lacks settings operations and no authenticated CLI was available. Check private repository plan support and existing rules before making changes. Preserve stronger rules. Require a PR, resolved conversations and both `integration (windows-latest)` and `integration (ubuntu-latest)`. Block force pushes and deletion. Add no approval count for this solo repository. CI requests only contents read and disables checkout credential persistence.

Scope covers [Phases 0 and 1](backlog.md). The live project was clean on main and the original health check passed. The independent code review found a stale temporary checkpoint collision and omitted task and research links. Unique temporary writes and expanded candidate coverage address both. Regression cases cover stale files and broken links in both areas. Windows verification explicitly selects Git Bash after an initial WSL launcher collision.

Repeat `bash scripts/verify.sh preflight` and `bash scripts/verify.sh acceptance` before accepting a changed candidate. Review the [contract](../docs/workspace-contract.md) and [manual scenarios](../tests/scenarios/acceptance.md). The owner approved the foundation and contract. No Phase 2 authorization is assumed.

## Local evidence

On 2026-12-21 Windows Git Bash passed preflight, targeted, full and acceptance. Ubuntu 22.04 under WSL passed acceptance. Ubuntu PyYAML separately parsed the registry, skill metadata and CI workflow. The independent reviewer rechecked both fixes and reported no remaining blockers. Git diff whitespace checks passed. Both real indexes were empty of changes and the forecaster remained clean.
