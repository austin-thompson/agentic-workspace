# Phase 9 - Human-initiated engineering workflows

[Roadmap](roadmap.md) / [First task](../tasks/P9-001.md) / [Knowledge index](../knowledge/index.md)

## Direction confirmed on 2026-12-24

A person chooses the work and the stopping point. The workspace should carry
that decision through verification, recovery and delivery. The first useful
outcome is one task that can resume after interruption without repeating an
approval or an external action.

These are design decisions for Phase 9. The [workspace rules](../AGENTS.md)
and [development loop](../workflows/development-loop.md) still govern execution.
This plan grants no runtime permissions.

| Owner decision | Intended behavior |
| --- | --- |
| Approve an implementation plan | Commit completed, verified changes locally within the approved repositories and scope. Stop at the requested review point. |
| Explicitly delegate delivery through merge | Push scoped branches, open PRs, repair routine in-scope failures and merge after required checks and reviews pass. Verify the merged revision and reconcile local state. |
| Start a new task | Require human initiation. Completing one milestone cannot start the next backlog item. |

An explicit limit such as "stop before push" takes precedence. Ask when scope
changes, authority expires or is revoked, evidence conflicts, or the next step
requires a separate decision. Never infer permission from an editable task
file. Respect platform approval prompts and branch protections.

## Product ownership

| Product | Owns | First integration |
| --- | --- | --- |
| Workspace | Task state, project discovery, policy, verification, Git delivery and recovery | Provide versioned CLI results for the current task, its evidence and its next permitted action. |
| AgentDash | Primarily read-only visibility into activity, usage, health and blockers | Show the affected project, reason and next decision. Hand off interaction to Switchboard. |
| Switchboard | Interactive sessions, project and provider selection, and presenting decisions | Invoke workspace commands and preserve standalone operation. Becoming the primary interface is a long-term goal. |

Start with the existing CLI and schema 1 JSON. Keep one writer for each
piece of state. Revisit a shared service if measured concurrency or recovery
failures justify its operational cost.

## Proposed sequence

| Stage | Outcome and exit check |
| --- | --- |
| 9.0 Baseline | Replay [Phase 8](phase-8.md#local-review) and [record cleanup](https://github.com/austin-thompson/agentic-workspace/pull/25). Identify which interruptions protected a decision and which repeated work. |
| 9.1 Contracts | Define who reads and writes each field. Demonstrate both clients can interpret a synthetic task and an unknown version safely. |
| 9.2 Delegation | Prototype a scope and stop point tied to a human instruction. Test expiry, revocation, changed targets and narrower instructions. |
| 9.3 Task lifecycle | Generate evidence from verified results. Detect stale handoffs and preserve unpublished material and outstanding gates. |
| 9.4 Delivery | Exercise local-only and through-merge flows in disposable repositories. Stop on a changed PR head, failed checks or missing review. |
| 9.5 Visibility | Expose redacted progress and blockers. Replaying an event must not duplicate an action. |
| 9.6 AgentDash | Show the task and its blocker without writing task state. |
| 9.7 Switchboard | Select a synthetic project and resume a task through the CLI. Test standalone fallback. |
| 9.8 Recovery | Interrupt before and after a simulated merge. Reconcile against the actual revision before retrying. |
| 9.9 Acceptance | Compare interruptions against 9.0, require zero unauthorized or duplicate actions and stop with the next backlog item untouched. |

Prioritize 9.0 through 9.4. Prototype recovery in the first workflow and
expand coverage in 9.8. Retain the manual CLI path if the prototype fails.

### Switchboard approval example

[SWB-004](../tasks/SWB-004.md) covers offline workspace discovery. In 9.2,
model live provider validation as a separate proposed SWB-005. Verify that
synthetic discovery can proceed while live calls remain blocked. Preserve
the [existing approval conditions](../tasks/SWB-004-handoff.md) through any
migration. Live inference requires explicit owner approval and fresh account
and spending confirmation.

## Later - continuous development

Revisit unattended backlog selection only when the owner wants continuous
development loops. First demonstrate reliable recovery, bounded resource use,
a stop control and auditability. Scheduling or unattended execution requires
a separate decision.
