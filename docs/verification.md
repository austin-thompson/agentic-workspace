# Verification guide

Use Git and Python 3.10+ (`python` on Windows, `python3` on Linux). Run from the root. Optional `bash scripts/verify.sh` shims invoke the same Python harness.

| Command | Scope |
| --- | --- |
| `python -B tests/integration/verify.py preflight` | Live Git boundaries and health, requires local projects |
| `python -B tests/integration/verify.py targeted` | Clean fixture, bootstrap twice, scripts, registry, skill metadata, client imports, preferences and links |
| `python -B tests/integration/verify.py full` | Targeted plus synthetic projects, worktrees, staging, task IDs, delivery evidence and health failure paths |
| `python -B tests/integration/verify.py acceptance` | Full plus negative controls, checkpoint recovery and [cross-process transfer](../tests/integration/interoperability.py) with and without scratch state |

Run the [client walkthrough](../tests/scenarios/acceptance.md#cross-client-acceptance) separately. Offline checks exercise files and CLI behavior. Only the live client can demonstrate that it applied the communication preferences.

The default is full. Exit zero means the selected checks passed. Run acceptance before handing off a task. Record the failing command, cause and remaining risk on failure.

The [harness](../tests/integration/verify.py) copies tracked and nonignored candidate files from the documented workspace areas into a temporary Git repository. It creates synthetic commits and a local clone there. It excludes real project trees and private state. Only use trusted candidate code. A temporary directory provides test isolation, not a security sandbox. CI checks committed content. Local tests also see unstaged files.

The registry and skills use constrained plain YAML formats. Checks cover those formats and relative inline link destinations, excluding fragments and remote URLs. File snapshots compare names and bytes. They do not check ACLs or timestamps. Synthetic staging checks ignore behavior and cannot detect arbitrary secrets. Review staged diffs separately.

## GitHub setup after authorization

[CI](../.github/workflows/ci.yml) runs acceptance on hosted Windows and Ubuntu for pull requests, pushes to main and manual runs. It requests read-only contents and leaves checkout credentials unpersisted. No deployment or secrets needed.

After both jobs have run successfully, require them on main, require PRs, disable force pushes and deletion, and restrict bypass. Check plan availability and avoid requiring an unavailable second human. Review changes to governance, tests and CI independently against the base branch. A PR can change its own checks. Local success does not prove hosted runner behavior.

Complete the [manual scenarios](../tests/scenarios/acceptance.md) before declaring the phase accepted.

## Native checks

Use trusted checkouts only. Activate an environment with the tools in
`requirements-checks.txt` on PATH. Use the project's own development environment
for the market service (market/.venv supplies Python and Ruff when present).
Run `ws lint`, `ws types` or `ws test` inside a checkout. Use `ws --json check --project osrs-market-suite` from elsewhere, or `.` for the workspace itself.
Bare `ws check` retains live preflight and acceptance.

The [command catalog](../config/checks.json) loaded by [native.py](../scripts/native.py) is explicit. Schema 1 includes the target,
attempted commands and native exit codes. Execution stops at the first failure.
Unavailable executables return 127 with a null native code. Run the printed command
in the target root (market/ for Market) to inspect raw diagnostics locally.
Workspace static scope covers `scripts/`, `tests/` and the Bash launcher via `config/checks.json`, which CI also invokes.

## Workspace impact

Run `ws map [TOPIC]` for inferred imports in scripts and integration tests.
`ws impact` lists staged, unstaged and nonignored untracked paths and their
transitive consumers. Renames show both paths. Add `--base SHA` for changes
since a unique merge base. `ws check --changed` accepts the same option.
Missing history, unknown files and uncertain dependencies select full.
Only a lone task_state.py edit gets an early grammar probe. Success still
requires full because the probe missed a seeded checkpoint version defect.

## Regression records

Run `ws --json debt` to inspect local exception records without running projects.
Each repository owns its root debt.json and checks it with its native tests.
Schema 1 exceptions require an id of the form `imports:relative/path:module`,
owner, reason and review trigger. Compare identities, never totals. Remove an
exception with its fix. A stale record or a new dependency fails the test.
Changes to exceptions require human review. These records cover the selected
import boundaries only. Unavailable and untracked targets have unknown debt.

## Workspace guardrails

Run `ws guard` (or `ws --json guard`) for fast, offline, deterministic policy checks configured in [config/guard.json](../config/guard.json):

| Command | Scope |
| --- | --- |
| `ws guard` | Skills/command policies, non-empty `config/checks.json` suites, unregistered integration test modules, repository security & Actions pinning, Markdown links/anchors/command drift, knowledge indexing, client imports and context budgets |
| `ws guard --staged` | Staged pre-commit checks: Git root boundary, default-branch protection, feature branch naming, whitespace/conflict markers, nested repos, private/secret paths, credential patterns, personal paths, large deletions and binary additions |
| `ws guard --pr --base origin/main` | Branch naming, default-branch protection, Conventional Commit subjects, PR title/body Brief validation (`--pr-title`, `--pr-body`, or `--pr-env`), and protected-policy baseline checks against `--base` |
| `ws guard --delivery [--task ID]` | Full guardrails plus branch/PR rules, local verification receipt freshness (`scratch/runs/_verify/`), and task lifecycle/handoff gates |

Activate the version-controlled repository-local pre-commit hook (`.githooks/pre-commit`, strictly `--local` without touching global Git config) with:

```bash
python scripts/bootstrap.py --install-hooks
```

Passing `ws lint`, `ws types`, `ws test` and `ws check --project` runs record local verification receipts under ignored `scratch/runs/_verify/` keyed by HEAD and working-tree fingerprint so subsequent edits invalidate stale evidence before delivery.

## Contract and library validators

Phase 9 contract modules (`scripts/contracts.py`, `scripts/delegation.py`,
`scripts/delivery.py`, `scripts/recovery.py`, `scripts/pool_routing.py`, and
`refresh_handoff_preserving_gates` in `scripts/lifecycle.py`) are reusable
library validators exercised by `tests/integration/*` rather than direct `ws`
CLI subcommands.
