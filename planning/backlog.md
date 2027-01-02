# Workspace backlog

## Phase 10 (active: verification engines; factory readiness deferred)

- **Active (`P10-001`–`P10-003`):** User-selectable verification engines ([DEC-005](../knowledge/decisions/DEC-005-verification-engines.md)) — single-source `config/checks.json` translation to Hobglobin TOML, `native` / `hobglobin` / `shadow` execution modes, persistent machine-local preference, and engine-aware verification receipts (also serves as live T5 validation for Hobglobin `v0.6.0`).
- **Deferred:** [Phase 10](phase-10.md) captures deferred single-machine factory readiness items (OpenCode permission hardening, reproducible agent config, clean-machine recovery rehearsal, delivery metrics, parallel delivery and bounded unattended execution), retained hygiene items (require `static` CI on `main`, align `README.md` with OpenCode) and the future dedicated entry-level server direction (M4 Mac mini 16 GB, Tailscale, Sunshine/Moonlight, optional local 2.7B–4B model). Prioritize product work and pull items in only when friction justifies them.

## Phase 9

[Phase 9](phase-9.md) (9.0–9.9) is complete across Workspace (P9-001–P9-009), AgentDash and Switchboard.

## Phase 8

P8-001 covers the [design and implementation sequence](phase-8.md) and future phase IDs. The [implementation record](phase-8.md#local-review) documents the merged milestones.

## Foundation

| Task | Deliverable and evidence | State |
| --- | --- | --- |
| P0-001 | [Architecture](../docs/architecture.md) and current baseline | Documented |
| P0-002 | [Principles](../docs/principles.md) | Approved |
| P0-003 | [Contract](../docs/workspace-contract.md) | Approved |
| P0-004 | [Roadmap](roadmap.md) and current task record | Ready |
| P0-005 | Disposable Git harness | Local pass |
| P0-006 | Positive and negative integration cases | Local pass |
| P0-007 | Four verification modes | Implemented |
| P0-008 | GitHub workflow | [PR run passed](https://github.com/austin-thompson/agentic-workspace/actions/runs/50948467971) |
| P0-009 | Windows and Ubuntu | Local and hosted pass at 7f9fe7a |
| P0-010 | [Main branch protections](history.md#main-branch-protections) | Verified 2026-12-22 |
| P0-011 | [Development loop](../workflows/development-loop.md) | Documented |
| P0-012 | Checkpoint and retry recovery | Local pass |
| P0-013 | Independent review and resolutions | See current |
| P1-001 | Validate foundation and live project health | See [evidence](current.md) |
| P1-002 | Resolve discovered defects | See current |
| P1-003 | Record known-good revision | Baseline a89b70b, CI fix 7f9fe7a |
| P1-004 | Human acceptance | Merged at a28d21d |

## Phase 2

P2-001 shipped in c325085 with the command interface, task records, named routines and simulated working day.

## Phases 3 through 7

| Task | Acceptance evidence |
| --- | --- |
| P3-001 | Exact revision, title only, rejection and replay |
| P4-001 | Fresh process recovers the indexed storage decision |
| P5-001 | Explicit selection, blocked work and recorded owner acceptance |
| P6-001 | Two isolated writers, combined verification and conflict rejection |
| P7-001 | Time-limited audit and hosted job summary |

See [current progress](current.md) for the integration baseline and remaining operational checks.

## One-time recovery exercise

On a fresh machine or disposable VM, follow the README using only published repositories and the documented recovery sources. Restore the registered clone, run `ws doctor` and workspace acceptance, then recover an indexed decision and identify the next Market task. Record missing prerequisites and any dependence on the original machine. Keep credentials and private data out of the evidence.

## CLI usability

P2-013 plans [agent interoperability](agent-interoperability.md), including instruction discovery, accurate task state and handoff tests across clients.

P7-003 covers post-merge cleanup and offline warnings for Git and planning records.

P7-002 tracks GitHub Actions upgrades, weekly update PRs and onboarding guidance, followed by offline maintenance checks in `ws doctor`.

P2-011 groups v1.1 launcher and dashboard, v1.2 task shortcuts and completion, and v1.3 agent discovery and delivery. See [commands](../docs/commands.md) for the user and agent interfaces.

## Future maintenance

Revisit scheduled, read-only [housekeeping](../workflows/housekeeping.md) if drift recurs between deliveries. First agree on cadence, a trusted machine with the local clones, redaction and a notification destination. Deduplicate unchanged findings and test an unavailable remote. Scheduling and automatic repairs require separate decisions.
