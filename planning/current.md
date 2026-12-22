# Milestone 1 review checkpoint

Approved baseline on workspace/trusted-foundation based on e2a9989. The base commit contains only the original README. Do not restore the base as a complete workspace.

Scope covers [Phases 0 and 1](backlog.md). The live project was clean on main and the original health check passed. The independent code review found a stale temporary checkpoint collision and omitted task and research links. Unique temporary writes and expanded candidate coverage address both. Regression cases cover stale files and broken links in both areas. Windows verification explicitly selects Git Bash after an initial WSL launcher collision.

Repeat `bash scripts/verify.sh preflight` and `bash scripts/verify.sh acceptance` before accepting a changed candidate. Review the [contract](../docs/workspace-contract.md) and [manual scenarios](../tests/scenarios/acceptance.md). The owner approved the foundation and contract. Verify hosted runs, protections and fresh client discovery separately. No Phase 2 authorization is assumed.

## Local evidence

On 2026-12-21 Windows Git Bash passed preflight, targeted, full and acceptance. Ubuntu 22.04 under WSL passed acceptance. Ubuntu PyYAML separately parsed the registry, skill metadata and CI workflow. The independent reviewer rechecked both fixes and reported no remaining blockers. Git diff whitespace checks passed. Both real indexes were empty of changes and the forecaster remained clean.
