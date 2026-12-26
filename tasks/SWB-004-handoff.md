# SWB-004 handoff

Repository: repo/switchboard
Revision: 1e57b51e76bab30b41c4cdbe0c6a1bed11d8072d
Local edits: none
Next: Test project selection, shared context and standalone fallback in synthetic directories. Keep live provider calls disabled.
Reviewed scope: Windows single-turn preview, embedded Python standard library worker, Rust process supervision, fixtures and docs. See [PR #1](https://github.com/austin-thompson/switchboard/pull/1).
Evidence: [PR #2](https://github.com/austin-thompson/switchboard/pull/2) added request ownership tests and bridge validation; [PR #5](https://github.com/austin-thompson/switchboard/pull/5) accepted uppercase `D` for permission denial and ignored Python bytecode; [PR #6](https://github.com/austin-thompson/switchboard/pull/6) clarified docs and preflight guards; [PR #10](https://github.com/austin-thompson/switchboard/pull/10) added stdlib-only workspace CLI project selection, task resume, and standalone fallback (Phase 9.7, `1e57b51`). Windows CI passed. For M0 findings see `repo/switchboard/docs/research-2026-12-23-providers.md`.
Pending approval: Additional M2 inference requires explicit owner approval and fresh confirmation of the same account and spending settings. M0 permission covered completed trials only.

Open checks from M0 and M2 before expanding live execution

- Verify account binding, credential precedence, reload and overage settings, quota freshness and shared balances across changes. Neither provider has an enforced spending boundary.
- Test native denial independently of interruption, cancellation, real descendant cleanup, discovery and recovery after restart. Keep grants disabled during these checks.
- Compare model selection, streaming and resumed conversations with the native clients. Distinguish fixture evidence from live results.

Update: Owner demonstrated both providers completing live turns. Antigravity requested a shared preferences read inside the workspace playground and completed in an unrelated temporary folder. See the M2.5 proposal in `repo/switchboard/docs/spec.md`.
