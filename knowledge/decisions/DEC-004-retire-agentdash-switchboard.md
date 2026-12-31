# Retire AgentDash and Switchboard in favor of OpenCode + opencode-quota

2026-12-31 · Accepted · [Knowledge index](../index.md) · [Product pivot lesson](../lessons/LES-001-product-pivot.md) · [Repository licensing](DEC-002-repository-licensing.md)

## Context and constraints

`agentdash` (Go terminal quota/activity dashboard) and `switchboard` (Rust multi-session agent switcher) were built to coordinate standalone Codex CLI and Antigravity CLI sessions across terminal splits.

Transitioning daily coding-agent work to OpenCode with the `opencode-quota` plugin (v6.7.1+) covers live rate limits across OpenAI and Antigravity (`google-agy-acp`), multi-range token/cost tracking, multi-session switching, approval review and notifications natively in one maintained client. Keeping two custom companion TUIs registered in `agentic-workspace` adds check, setup and maintenance overhead without unique value once standalone CLI panes are retired.

## Options and trade-offs

- **Keep maintaining both repos alongside OpenCode:** Preserves standalone Codex/Antigravity CLI visibility, at the cost of ongoing quota-scraper churn, dual-toolchain checks (Go + Rust) and workspace clutter.
- **Narrow `agentdash` to an activity-only pane or wrap `opencode-quota` JSON:** Reduces quota maintenance, but still duplicates OpenCode's native session and notification UI.
- **Retire and archive both repositories:** Removes dead workspace plumbing and local hooks while preserving Git history and MIT-licensed portfolio code read-only on GitHub.

## Decision and rationale

Retire both `agentdash` and `switchboard` and transition daily agent coordination to OpenCode with `opencode-quota`:

- Deregister `repo/agentdash` and `repo/switchboard` from [config/repos.yaml](../../config/repos.yaml) and [config/checks.json](../../config/checks.json).
- Generalize workspace JSON contract parsing (`parse_handoff_view` in `scripts/contracts.py`) and remove companion TUI setup instructions tied to the retired clones.
- Add an archive notice to each repository's `README.md`, archive both repositories on GitHub, uninstall local `agentdash` hooks and remove local clones/binaries.

## Consequences, verification and revisit trigger

- Active registered clones drop to `repo/osrs-market-suite`; workspace verification (`ws lint`, `ws types`, `python -B tests/integration/verify.py acceptance`) must pass with the updated registry, config, docs and contract tests.
- Revisit only if daily work moves back to running multiple standalone, non-OpenCode CLI runtimes in parallel where OpenCode and its plugin ecosystem cannot provide unified quota or attention tracking.
