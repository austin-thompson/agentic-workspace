# Phase 10 - Single-machine factory readiness (proposed)

[Roadmap](roadmap.md) · [Backlog](backlog.md) · [Knowledge index](../knowledge/index.md)

Status: **Proposed / deferred** (captured 2027-01-01). No active implementation commitment. Prioritize building and using products (~70% product work, ~20% factory improvements driven by real friction, ~10% research/experimentation) and pull stages in only when actual need warrants them.

These notes grant no runtime permissions. The [workspace rules](../AGENTS.md) and [development loop](../workflows/development-loop.md) govern execution.

## Baseline (2027-01-01)

Single-machine supervised operation is working on OpenCode V2 + `opencode-quota` ([DEC-004](../knowledge/decisions/DEC-004-retire-agentdash-switchboard.md)), `ws` CLI, independent repositories and GitHub branch protections. The main gaps before semi-autonomous or dedicated-server operation are enforced tool permissions, proven clean-machine recovery, lightweight delivery metrics and an approved work queue.

## Proposed sequence

| Stage | Outcome and exit check |
| --- | --- |
| 10.1 Permissions | Harden OpenCode `build` permissions with explicit rules for external publishing (`git push`, PR/merge actions), destructive Git operations, sensitive files, outside-workspace access and installs/global config. Plan OS-account and credential isolation before unattended workers. |
| 10.2 Reproducible agent config | Keep portable OpenCode configuration (model routing, custom agents, commands, plugin settings) backed up in a private, unregistered repository under `repo/` (see [private repositories](../workflows/onboarding.md#private-repositories)) while keeping the public [setup guide](../docs/setup.md) independently usable. |
| 10.3 Recovery rehearsal | Complete the [one-time recovery exercise](backlog.md#one-time-recovery-exercise) on a fresh machine or disposable VM using published repositories plus private config backup, without relying on prior chat history. |
| 10.4 Delivery metrics | Add a lightweight structured delivery record and `ws` report covering lead time, first-pass verification rate, rework by model, review defect catch rate, human interventions and approximate cost per feature. Defer dashboards. |
| 10.5 Parallel delivery | Exercise two independent implementation sessions in isolated worktrees on real work, passing combined verification and review without conflicts. |
| 10.6 Bounded unattended run | Prototype an approved work queue (ready → claimed → in progress → verified → awaiting approval → completed/blocked) with exclusive ownership, abandoned-task recovery, failure escalation and scheduled read-only [housekeeping](../workflows/housekeeping.md). Keep human approval before publishing. |

## Retained hygiene items

Low-effort improvements identified during the 2027-01-01 assessment to address when convenient:

- **Require `static` CI job on `main`:** Add `static` alongside `integration (ubuntu-latest)` and `integration (windows-latest)` in the workspace `Protect main` ruleset.
- **Align `README.md` client guidance:** Update primary client references in `README.md` to reflect OpenCode V2 adoption.

## Later — Dedicated entry-level server

Target architecture for moving from single-machine supervised work to always-on remote coordination (availability, isolation and concurrency) without redesigning the workspace:

| Component | Role and constraints |
| --- | --- |
| M4 Mac mini (16 GB) | Dedicated always-on coordination and development server running OpenCode, `agentic-workspace`, project clones, scheduled read-only jobs and backups. |
| Tailscale | Private VPN for remote SSH/coding-agent access; no publicly exposed development interfaces. |
| Sunshine + Moonlight | Full graphical desktop streaming over the private network (subject to macOS compatibility verification). |
| Local 2.7B–4B model (optional) | Lightweight quantized inference for task classification, log summarization, commit suggestions and simple routing. Benchmark before depending on it so 16 GB unified memory retains headroom for dev tools and concurrent sessions. |

## Considerations — Production operations

Keep deployment pipelines, environment management, application monitoring, rollbacks, automated backups/restoration and incident response deferred until a hosted product requires them.
