# Workspace integration

The [Phase 9.0 replay](../tasks/P9-001.md) is recorded locally. Review the baseline before starting [9.1](phase-9.md). Phase 8 merged across all four repositories. See the [delivery history](history.md).

## Housekeeping on 2026-12-24

- Include [AGENTDASH-003](../tasks/AGENTDASH-003.md) with this plan when publishing. The release branch is already gone. The main macOS job lacked a runner.
- [P7-002](../tasks/P7-002.md) hosted checks are confirmed. [P8-002](../tasks/P8-002.md) still lacks independent review evidence for its local checkpoint.
- [P2-013](../tasks/P2-013.md) covers offline behavior. Complete the [client walkthroughs](../tests/scenarios/acceptance.md#cross-client-acceptance) before claiming live compatibility.
- Rebuilt both local Switchboard executables at `adeb09f` with frozen dependencies. Formatting, Clippy and 18 tests passed. The [live inference gate](../tasks/SWB-004-handoff.md) remains in effect.
