# SWB-004 handoff

Repository: repo/switchboard
Revision: 85ed85e1b80bca7e79e32ff05f71f1400f34a0e6
Reviewed scope: Windows single-turn preview, embedded Python standard library worker, Rust process supervision, fixtures and docs. See [PR #1](https://github.com/austin-thompson/switchboard/pull/1).
Evidence: See [task](SWB-003.md) and [M0 findings](../research/2026-12-23-switchboard.md). Use the isolated Cargo environment in [M1](SWB-002.md).
Pending approval: Additional M2 inference requires explicit owner approval and fresh confirmation of the same account and spending settings. M0 permission covered completed trials only.

Open checks from [M0](SWB-001.md) and [M2](SWB-003.md) before expanding live execution

- Verify account binding, credential precedence, reload and overage settings, quota freshness and shared balances across changes. Neither provider has an enforced spending boundary.
- Test native denial independently of interruption, cancellation, real descendant cleanup, discovery and recovery after restart. Keep grants disabled during these checks.
- Compare model selection, streaming and resumed conversations with the native clients. Distinguish fixture evidence from live results.

Update: Owner demonstrated both providers completing live turns. Antigravity requested a shared preferences read inside the workspace playground and completed in an unrelated temporary folder. See the [M2.5 proposal](../planning/switchboard.md#m25-workspace-integration-proposal). First safe step is a synthetic workspace discovery test.
