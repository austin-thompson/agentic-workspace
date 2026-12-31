# Workspace integration

[Phase 9](../planning/phase-9.md) (9.0 through 9.9) is complete across Workspace (P9-001–P9-009), AgentDash ([PR #19](https://github.com/austin-thompson/agentdash/pull/19)), and Switchboard ([PR #10](https://github.com/austin-thompson/switchboard/pull/10)). Phase 8 merged across all four repositories. See the [delivery history](history.md).

## Housekeeping on 2026-12-24

- AgentDash quota/cost release shipped; the release branch is gone and the main macOS job lacked a runner.
- P7-002 hosted checks are confirmed. The owner accepted P8-002 after retrospective review.
- P2-013 covers offline behavior. Complete the [client walkthroughs](../tests/scenarios/acceptance.md#cross-client-acceptance) before claiming live compatibility.
- Rebuilt both local Switchboard executables at `adeb09f` with frozen dependencies (local Rust toolchain in `scratch/rust-m1` was later removed; Windows CI verified `554e6dd`). The live inference gate remains in effect.

## Housekeeping on 2026-12-25

- Pure-Python workspace CLI ([PR #31](https://github.com/austin-thompson/agentic-workspace/pull/31)), `/simplify` skill ([PR #32](https://github.com/austin-thompson/agentic-workspace/pull/32)), and Pass 1 cross-repo doc/housekeeping fixes ([PR #33](https://github.com/austin-thompson/agentic-workspace/pull/33)) merged.
- Go stale/obsolete binary detection and refresh are now part of workspace housekeeping; `repo/agentdash` local binary refreshed and obsolete `bin/agentdash-hooks.exe` removed.

## Housekeeping on 2026-12-31

- Retired `agentdash` and `switchboard` in favor of OpenCode + `opencode-quota` ([DEC-004](../knowledge/decisions/DEC-004-retire-agentdash-switchboard.md)); deregistered both clones from `config/repos.yaml` and `config/checks.json` and generalized `scripts/contracts.py`.
