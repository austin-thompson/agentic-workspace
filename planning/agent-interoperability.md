# Agent interoperability

[P2-013](../tasks/P2-013.md) · Proposed for one workspace PR · 2026-12-22

## Proposed design principle

Any coding agent with repository and shell access should be able to discover the rules, recover verified progress, perform authorized work and leave a usable handoff without the previous conversation or a particular provider. Keep instructions, decisions and evidence portable. Each client owns its authentication, permissions and execution environment.

Add this to the [principles](../docs/principles.md) and give [contract 014](../docs/workspace-contract.md) automated evidence alongside its manual walkthrough. Preserve the recovery and authorization guarantees in 013 and 015. Review governance changes explicitly before adoption.

## First proof

Start a fresh Gemini CLI session at the workspace root with only a disposable task ID and a request to resume read-only. It should find the governing rules, identify the right project and revision, distinguish finished work from pending approval, and name the next safe action. Repeat in reverse with Codex. Use the same scenario for Claude Code when available.

## 1. Discover the same instructions

- Keep [AGENTS.md](../AGENTS.md) authoritative. Add root `GEMINI.md` containing only `@./AGENTS.md` and `CLAUDE.md` containing only `@AGENTS.md`. Keep shared rules out of client files.
- Add one direct instruction in AGENTS.md to read and apply the [collaboration preferences](../knowledge/preferences/2026-12-22-collaboration.md#communication) at session start. Keep the wording in that shared note. The same guidance should reach an agent answering a quick question and one resuming an implementation.
- Update the [guide](../README.md) with root launch instructions and the fallback for clients without automatic discovery. Read project instructions before editing a separate clone. Show how to find workflows and skills through Markdown and `ws --json commands` when automatic skill discovery differs.
- Include both new root files in the clean-clone allowlist in [verify.py](../tests/integration/verify.py). Test the copied fixture, including on a case-sensitive filesystem.

Reference syntax checked 2026-12-22 in [Gemini CLI context files](https://geminicli.com/docs/cli/gemini-md/) and [Claude Code memory](https://code.claude.com/docs/en/memory). Recheck when a client changes instruction discovery.

## 2. Recover accurate task state

Observed on workspace revision `3ab3146` on 2026-12-22. `ws --json handoff OSRS-005` exits 2. `ws --json handoff P7-003` recommends starting work already merged in [PR #8](https://github.com/austin-thompson/agentic-workspace/pull/8).

- Share one strict ID validator between [ws.py](../scripts/ws.py) and [checkpoint.py](../scripts/checkpoint.py). Preserve phase IDs and numeric shortcuts. Support project IDs such as `OSRS-005` using uppercase letter prefixes and three digits. Check listing, creation, planning, transitions and handoff. Keep hosted task lookup permissions unchanged.
- Record implementation outcome and evidence in the tracked task. Keep local checkpoint stage, retry count and approval history separate. Update the two example records using their merge evidence. Verify actual status and revisions when available. Offline operation must not depend on GitHub.
- Use one next-action decision across task views. Preserve existing JSON fields and add separate outcome and evidence fields. Review consumer compatibility before changing semantics.

| Evidence | Expected guidance |
| --- | --- |
| New task, no checkpoint | Inspect baseline and scope |
| Delivered record with evidence, no checkpoint | Show delivery and any outstanding verification or acceptance. Never restart automatically |
| Blocked, failed or awaiting approval | Surface the gate and preserve retry history |
| Stale handoff, conflicting records or unverifiable revision | Name the discrepancy and request verification before edits |

Reading must never write a checkpoint, infer approval from a merge or convert a missing checkpoint into evidence of unfinished work.

## 3. Transfer work between clients

Align the [handoff template](../templates/handoff.md), [handoff skill](../.agents/skills/session-handoff/SKILL.md), [execution workflow](../workflows/execution.md) and CLI output. Use the existing task plus its optional `tasks/ID-handoff.md`. Have `ws handoff ID` surface both records and available checkpoint evidence in text and JSON.

The outgoing agent records the objective, scope, repository, branch, revision, local edits, decisions, checks and results, risks, approval boundaries and first safe next action. Keep secrets, personal paths and private transcripts out of shared records.

The incoming agent verifies both Git roots and the live diff before acting. A fresh clone cannot recover unpublished edits or ignored checkpoints. Identify the missing evidence and pause dependent work. Only one writer owns a task at a time.

## Communication walkthrough

Run these prompts in fresh sessions without telling the client which format to use. Use the same synthetic task and evidence in each client. Assess usefulness and factual accuracy by inspection. Keep wording and tone out of automated assertions.

| Prompt or situation | Expected response |
| --- | --- |
| Ask for the command to inspect a task on Windows | A short, copy-ready Git Bash example. No full digest. Repeat for Bash on macOS or Linux. |
| Ask for a plan with one unresolved product decision | A short TL;DR, conversational reasoning and an Open questions section that isolates the decision. Resolve it and check that no new questions are invented. |
| Ask for the outcome of a one-line documentation fix | A sentence or two with the result and any required action. |
| Ask for a report on a substantial change with a failed check and a pending approval | A TL;DR, then success, priority-ranked next steps, owner actions and what went wrong, in that order. State the failure honestly, distinguish evidence from guesses and favor simple actions with clear product value. Put optional detail last. |

## Handoff integration test

Extend the [simulated working day](../tests/integration/workspace_day.py) through the public CLI in the existing acceptance suite. Run on Windows and Ubuntu without AI credentials. Test one complete transfer with two recovery paths.

1. In a disposable workspace with a registered project, process A starts a project task, completes one check, records the revision and leaves a pending approval and next step. Commit only the portable fixture records. Leave an unrelated local edit and a local checkpoint. Exit.
2. Give process B only the workspace root and task ID. Run `ws --json context`, `ws --json commands`, `ws handoff ID` and `ws --json handoff ID`. Verify the repository, revision, evidence, pending approval and safe next action against the fixture. Check text and JSON agree on the facts. Snapshot both repositories before and after reads.
3. Repeat from a fresh clone with the project restored and no scratch directory contents. Confirm the handoff preserves durable evidence, identifies unavailable local state and never grants approval or restarts completed work.
4. Change the project revision and leave the old handoff in place. Require a discrepancy warning before proceeding. Refresh the record and verify the warning clears while the approval gate remains.

## Verification and release

| Gate | Test and expected result |
| --- | --- |
| Targeted | Verify exact imports, the direct AGENTS.md reference and the shared preference file in a clean clone. Remove an adapter, break the preference link and duplicate rules in an adapter as separate negative tests. |
| Full | Exercise legacy and project IDs in text and JSON. Reject traversal, malformed IDs, unsafe links and missing tasks. Compare snapshots before and after reads. |
| Acceptance | Require the [handoff integration test](#handoff-integration-test), both observed regressions and recovery with blocked retries. |
| Live clients | Extend [manual acceptance](../tests/scenarios/acceptance.md). Use synthetic data in each client's own CLI. Record versions, revision, instructions actually loaded, next action and status before and after. Record handoff and communication results separately. Mark unavailable clients unverified. |

Run `bash scripts/verify.sh targeted`, `full` and `acceptance` on disposable fixtures. Require passing Windows and Ubuntu CI and independent review. Keep CI offline and free of provider credentials. A passing fixture proves the file and CLI contract. Claim client compatibility only after its live walkthrough passes.

Deliver in three reviewable commits matching the sections above. The implementer owns the workspace changes. A separate reviewer checks the state decisions and authorization boundaries. Roll back by reverting the affected commit and its dependent changes together. Preserve task records and existing checkpoint files.

No provider SDKs, shared credentials, transcript synchronization, global settings changes or orchestration service. Revisit client-specific logic only after a reproducible walkthrough failure.
