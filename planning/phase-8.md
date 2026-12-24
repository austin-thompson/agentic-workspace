# Phase 8 - Self-governing repositories

[Roadmap](roadmap.md) / [Backlog](backlog.md) / [Planning task](../tasks/P8-001.md)

Proposed 2026-12-24. The planning task covers this design and extensible phase IDs. The original design follows. See the [local review](#local-review) for implemented scope and limitations.

## Outcome

A contributor entering an unfamiliar repository can locate a change, check it locally, correct a precise failure and reproduce the integration result without reading every file or loading the whole test log. Measure the first useful outcome with one workspace change and one deliberately broken fixture.

Keep each repository independently runnable. Its maintainers own types, dependencies, tests and native verification commands. The workspace owns discovery, selection and reporting. Preserve the [workspace contract](../docs/workspace-contract.md), [existing checks](../docs/verification.md) and [shallow dependency guidance](../knowledge/preferences/2026-12-22-shallow-dependencies.md).

## Verification tiers

| Tier | When and scope | Evidence and escalation |
| --- | --- | --- |
| Immediate | While editing, run local format checks, syntax and editor diagnostics where available | Point to a file and line. Keep fixes opt-in. |
| Fast | After a coherent edit, proposed `ws check --changed` runs relevant lint, types and tests | Show selected files, dependents and omissions. Broaden to full on uncertain impact. |
| Full | Before delivery, run the repository's complete static, architecture, unit and integration checks | A clean checkout and an edited checkout use the same native commands. Required checks must pass. |
| Acceptance | Before integration, exercise disposable clones, failures, recovery and user scenarios | Keep workspace `ws check` running live preflight plus acceptance. CI verifies the candidate revision. |
| Scheduled | On an approved cadence, run expensive mutation, dependency, performance or drift checks | Report new findings with a reproducer and owner. Promote reliable checks only after measuring cost and noise. |

These are feedback points. Keep the existing preflight, targeted, full and acceptance scripts callable. Targeted exercises a fixed fixture suite. Changed-file selection needs its own evidence. Scheduled checks supplement integration gates.

## Now - prove the interface

1. Capture the baseline in a disposable workspace. Record the revision, native command, elapsed time, files opened, diagnostic size and available checks. Time the same small change twice and distinguish cold and warm runs.
2. Prototype one read-only path from a task ID to its parser and tests. Use a valid future phase and a malformed ID. Compare the focused result with full verification. Include a missing tool and an unknown file.
3. Show a short summary on success. On failure provide the check, stable rule ID where available, relative path and line, reason, reproducer and access to redacted details. Preserve the native exit status in JSON. Record passed, failed, skipped and unavailable separately. A missing required tool or failed discovery cannot yield success.
4. Reuse existing scripts before adding configuration. If search and native commands are already faster and equally reliable, keep them and drop the extra wrapper. Expand to another repository only after the prototype catches the fault, leaves Git state unchanged and reduces reading or turnaround.

## Extension rules

- Separate identifiers from inventory. A phase ID has a grammar independent of the roadmap. Verify existence when opening the record and authorization when acting. Keep closed sets for validated states, permission boundaries and supported operations.
- Give each fact one owner. Reuse the task parser, project registry and CLI catalog. Derive counts, help, maps and validation from the applicable source. Keep independent expected behavior in tests so a broken producer cannot certify itself.
- For each extension point, add a valid item outside today's inventory in a fixture. Exercise discovery, execution, text and JSON reporting, rejection of malformed input and recovery. Look for copied ranges, fixed counts, positional assumptions and hard-coded paths.
- First follow-up candidates are the six-skill inventory assertion and enumerated skill checks. Discover additional skills while retaining checks for mandatory ones. A seventh fixture must appear once and a missing required skill must still fail.
- Keep schema 1 consumers working. Add optional fields compatibly, test older consumers and version incompatible changes explicitly. Unknown operations must fail clearly. Never execute commands merely because a discovered file advertises them.

## Next - implementation sequence

Each row is a separately reviewable increment. Create an implementation task when starting it. Capture before and after evidence, including a failing control and recovery. Apply the regression baseline before enabling new blocking rules on existing code.

| Milestone | Owner and change | Exit test |
| --- | --- | --- |
| 8.0 Baseline | Workspace, inventory native checks and run the prototype above | Reproduce the fault and measure time and output against the existing workflow. |
| 8.1 Discovery | Workspace, update onboarding examples, skill checks and naming guidance | A fresh contributor finds a module and tests by path. Adding a skill requires no count edit. |
| 8.2 Types and lint | Workspace first, then each project owns its tool configuration and CI | Native checks catch a wrong domain type and malformed input. Existing debt is recorded separately. |
| 8.3 Commands | Workspace, extend the CLI catalog, help, completion, JSON and integration fixtures | Native and wrapped results agree on pass, failure, missing tooling and unsupported checks. |
| 8.4 Boundaries | Each project, enforce one real dependency rule and one versioned input contract where applicable | A forbidden import and invalid payload fail with useful messages. Supported older data still loads. |
| 8.5 Impact | Workspace, prototype focused maps and conservative selection against full runs | An indirect consumer is included. Unknown changes fall back to full. Reject the optimization if it misses a regression. |
| 8.6 Regression control | Projects own exception records. Workspace summarizes them | A new violation fails even if an unrelated old one disappears. Fixed exceptions cannot return silently. |
| 8.7 Correctness | Project owners, add properties and contract fixtures around risky behavior | Seed a realistic defect that the new tests catch. Keep a deterministic reproducer. |
| 8.8 Bootstrap | Workspace, fold proven defaults into onboarding and project-bootstrap | A disposable project can run checks without the workspace. Repeated onboarding preserves local changes. |

## Language and repository tracks

Baseline from local CI files on 2026-12-24. Recheck each clone's instructions and configuration before editing. Record each project's rollout and revisions in its own history.

| Track | Starting point | First proposed experiment |
| --- | --- | --- |
| Workspace | Python and Bash, disposable verification | Type the task boundary and validate external JSON before use. Trial one Python checker, Ruff and ShellCheck on a small slice. |
| OSRS Market Suite | Python, Ruff and unittest | Select one of mypy or Pyright using the same fixture. Distinguish item IDs, quantities and gold. Check ranges at ingestion and test fee monotonicity under fixed trade inputs. |
| AgentDash | Go build, vet and tests | Use distinct named IDs, explicit errors and narrow interfaces. Test malformed input and concurrent access where relevant. Evaluate Staticcheck and race testing separately. |
| Switchboard | Rust build, fmt, Clippy and tests | Use newtypes, validated constructors, enums and explicit error variants. Test invalid transitions and round trips for persisted values. |

Prefer native compilers and analyzers. Type public interfaces, model absence explicitly and validate untrusted data at runtime. Require a local reason for escape hatches. Choose domain types where swapping values is plausible. Avoid a shared cross-language type framework.

## Discovery and command design

Use directories for domains and filenames for responsibilities. Follow native conventions such as Python `test_pricing.py` and Go `pricing_test.go`. Retain stable task IDs and use `ws tasks` for titles. Rename during relevant changes when the navigation benefit justifies migration. Enforce observable boundaries such as disallowed imports independently of filenames.

Keep the [skill invocation policy](../knowledge/decisions/2026-12-24-skill-invocation.md). Keep maps on demand, omit private and generated trees and derive entries from paths, symbols, imports and existing documentation. Label inferred relationships. Preserve the distinction between source characters and measured model tokens.

| Interface | Contract |
| --- | --- |
| Existing `ws context`, `ws doctor`, `ws check` | Retain caller discovery, health diagnostics and workspace acceptance semantics. |
| Proposed `ws lint`, `ws types`, `ws test` | Resolve the caller's repository and run a supported native check. Show the target. Require an explicit choice when ambiguous. |
| Proposed `ws check --project ID` | Run the selected repository's complete verification contract. Never implicitly run every clone. |
| Proposed `ws map [topic]`, `ws impact` | Show relevant entry points, dependents, tests and uncertainty without executing project code. |
| Proposed `ws check --changed` | Include staged, unstaged and untracked work, deletions and both sides of renames. In CI compare with a verified merge base. Broaden for shared configuration, lockfiles, unknown dependencies or missing baselines. |
| Later `ws debt`, `ws explain RULE` | Surface owned exceptions and existing rule guidance when repeated diagnostics justify a shortcut. |

## Later - controls and measurement

Start new rules in report mode on existing code. Identify exceptions by rule and affected symbol or path, with a reason, owner and review trigger. Reject new violations once the rule is reliable. Retire resolved entries. Review baseline changes separately from implementation fixes.

Compare representative changes for time to first relevant file, files opened, output size, verification duration, false alarms, escaped defects and recurring review findings. Record tokens only when observed. Set budgets after measuring. Track adoption per repository. A fast check that misses a full-suite regression loses eligibility for selective execution until fixed.

## Rollback and approvals

Keep native commands and existing CI gates available during rollout. Revert a faulty adapter independently, fall back to full checks for uncertain selection and return a noisy experimental rule to advisory review. Preserve existing protections and record residual risks in the owning task.

Use disposable fixtures for destructive cases. Installations, governance changes, external actions, schedules, commits and pushes require explicit authorization. This plan grants none. Revisit additional infrastructure only when repeated failures or measured costs justify it.

## Local review

Merged via [workspace #24](https://github.com/austin-thompson/agentic-workspace/pull/24), [AgentDash #8](https://github.com/austin-thompson/agentdash/pull/8), [Market #12](https://github.com/austin-thompson/osrs-market-suite/pull/12) and [Switchboard #2](https://github.com/austin-thompson/switchboard/pull/2).

| Stage | Workspace evidence |
| --- | --- |
| 8.0 | [Baseline](../tasks/P8-002.md) |
| 8.1 | [Discovery](../tasks/P8-003.md) |
| 8.2 | [Types and lint](../tasks/P8-004.md) |
| 8.3 | [Native commands](../tasks/P8-005.md) |
| 8.4 | [Boundaries](../tasks/P8-006.md) |
| 8.5 | [Impact and rejected optimization](../tasks/P8-007.md) |
| 8.6 | [Regression control](../tasks/P8-008.md) |
| 8.7 | [Mutation controls and project revisions](../tasks/P8-009.md) |
| 8.8 | [Standalone bootstrap](../tasks/P8-010.md) |

Review the [native command coverage](../docs/verification.md#native-checks),
version handling and project-owned exception files. Impact is advisory and
always retains full verification on success. Live providers, hosted CI,
publishing and scheduled jobs remain outside this local implementation.
