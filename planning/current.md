# Workspace integration

[Phase 9.0](../tasks/P9-001.md) (baseline), [Phase 9.1](../tasks/P9-002.md) (schema 1 JSON contracts and client version safety), [Phase 9.2](../tasks/P9-003.md) (scoped delegation, stop points and Switchboard SWB-004/SWB-005 split), and [Phase 9.3](../tasks/P9-004.md) (verified evidence, stale handoffs and gate preservation) are complete. Next up: [Phase 9.4 Delivery](phase-9.md). Phase 8 merged across all four repositories. See the [delivery history](history.md).

## Housekeeping on 2026-12-24

- AgentDash quota/cost release shipped; the release branch is gone and the main macOS job lacked a runner.
- [P7-002](../tasks/P7-002.md) hosted checks are confirmed. The owner accepted [P8-002](../tasks/P8-002.md) after retrospective review.
- [P2-013](../tasks/P2-013.md) covers offline behavior. Complete the [client walkthroughs](../tests/scenarios/acceptance.md#cross-client-acceptance) before claiming live compatibility.
- Rebuilt both local Switchboard executables at `adeb09f` with frozen dependencies (local Rust toolchain in `scratch/rust-m1` was later removed; Windows CI verified `554e6dd`). The [live inference gate](../tasks/SWB-004-handoff.md) remains in effect.

## Housekeeping on 2026-12-25

- Pure-Python workspace CLI ([PR #31](https://github.com/austin-thompson/agentic-workspace/pull/31)), `/simplify` skill ([PR #32](https://github.com/austin-thompson/agentic-workspace/pull/32)), and Pass 1 cross-repo doc/housekeeping fixes ([PR #33](https://github.com/austin-thompson/agentic-workspace/pull/33)) merged.
- Go stale/obsolete binary detection and refresh are now part of workspace housekeeping; `repo/agentdash` local binary refreshed and obsolete `bin/agentdash-hooks.exe` removed.
