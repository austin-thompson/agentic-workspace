# AgentDash quota bars and USD cost estimates

Status: complete
Repository: repo/agentdash
Revision: 7bbaa0e471cd9a37d617e080c8cade3732052822
Evidence: [PR #9](https://github.com/austin-thompson/agentdash/pull/9) merged at `7bbaa0e` ([CI run 51628889638](https://github.com/austin-thompson/agentdash/actions/runs/51628889638) passed on Windows, Ubuntu, and macOS). [v0.3.0 release](https://github.com/austin-thompson/agentdash/releases/tag/v0.3.0) published.

- **Goal:** Make remaining quota scannable at a glance and surface rough API-equivalent USD cost estimates for 5-hour local token usage, while keeping `agentdash` zero-config and ephemeral.
- **Scope:**
  - **Two-line quota bars:** Render a 10-cell remaining-quota bar (`█`/`░`) directly below each `5h` and `Weekly` cell in `QUOTA`, matching the row's color tone (`warn`, `stale`, `dim`).
  - **Built-in USD estimates:** Add a small hardcoded Go pricing map (exact model + family/prefix fallback) pricing `uncached input`, `cached input`, and `output` (including `reasoning`) separately.
  - **Display:** Show `~$X.XX` (or `—` when unmapped) beside each provider in `LOCAL TOKENS (5h)` and beside each model in `TOKENS BY MODEL (5h)`.
  - **Docs & tests:** Add unit tests for bar rendering and pricing/cost calculations, and update `README.md`.
- **Exclusions / Backlog:**
  - Multi-day or persistent cost history (SQLite/ledger) — deferred to a later iteration.
  - External `pricing.json` config file or `doctor` config checks — deferred until rate updates become painful.
- **Completion criteria:**
  - [x] Quota rows render remaining percentage + reset timer on line 1 and aligned `█`/`░` bars on line 2 without wrapping in a 40–50 col pane.
  - [x] `LOCAL TOKENS (5h)` and `TOKENS BY MODEL (5h)` display rough `~$X.XX` API-equivalent estimates (accounting for cached input) or `—` when unmapped.
  - [x] `go test ./...` and `go vet ./...` pass in `repo/agentdash`.

The [main run](https://github.com/austin-thompson/agentdash/actions/runs/51634740441) passed Windows and Ubuntu on 2026-12-24. GitHub could not allocate a macOS runner. The three-platform pass above covers PR head bc9e2b5. The owner chose to skip the retry. The published tag matches the merge.
