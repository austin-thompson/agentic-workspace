# Workspace command contract

Run `python scripts/ws.py` (`python3` on Linux) or the optional `bash scripts/ws` shim from the workspace root with Git and Python 3.10+. An explicit path to the script works from other directories. No installation is needed for this form. GitHub CLI (`gh`) is optional and used only for hosted PR workflows; offline workspace commands and tests run without it.

## Setup and removal

Use a trusted checkout. Run `python scripts/setup_ws.py` on Windows or `python3 scripts/setup_ws.py` on Linux and WSL. Windows installs PowerShell (`ws.ps1`), command prompt (`ws.cmd`) and optional Bash (`ws`) launchers in `%LOCALAPPDATA%\agentic-workspace\bin` that invoke Python directly without requiring Git Bash, and appends that directory to the user PATH if needed. Restart the terminal application to inherit changes. Linux installs a wrapper in `~/.local/bin`. If needed, add `export PATH="$HOME/.local/bin:$PATH"` to your own login configuration. Install WSL separately from Windows.

Repeat setup to check the installation. Append `--remove` to remove matching wrappers before moving the checkout. The Windows installer removes only its own PATH entry. Use `--bin DIRECTORY` to create or remove wrappers without updating PATH. Setup refuses conflicting files. Use `Get-Command ws -All` or `type -a ws` to diagnose shadowing. If PowerShell policy disallows scripts, use `ws.cmd` or Git Bash.

Optional completion for a trusted session uses `source <(ws completion bash)` in Bash or `ws completion powershell | Out-String | Invoke-Expression` in PowerShell. Neither edits a profile. Set `NO_COLOR=1` to disable dashboard color.

## Commands and agent interface

| Command | What it does |
| --- | --- |
| `ws` | Show branch, health, active project, task counts and command hints. |
| `ws help [TOPIC]` | Show usage or focused help. |
| `ws projects` | List registered projects and mark the active one. |
| `ws doctor` | Report dependencies and run preflight. |
| `ws housekeeping [--remote]` | [Review cleanup candidates](../workflows/housekeeping.md) offline or compare live Git branches. |
| `ws version` | Show CLI version. |
| `ws tasks [--all]`, `ws morning`, `ws check`, `ws handoff ID` | Short forms of task list and named routines. |
| `ws add`, `ws start`, `ws blocked`, `ws done` | Short forms for creating and updating P0 tasks. |
| `ws task ACTION ...` | Manage tasks and record progress with evidence. |
| `ws debt` | Summarize repository-owned dependency exceptions. |
| `ws map [TOPIC]` | Infer local Python imports by module path. |
| `ws impact [--base SHA]` | List workspace edits, inferred consumers and check selection. |
| `ws --json context` | Read machine-readable caller and workspace context. |
| `ws --json commands` | Discover arguments, task events and stages. |
| `ws completion bash \| powershell` | Print a shell completion script for this session. |
| `ws deliver` | Print the [delivery skill](../.agents/skills/deliver/SKILL.md). |
| `ws status` | Show branch, revision, local changes and registered project health. |
| `ws run morning` | Check status and list tasks. |
| `ws plan ID [ID ...]` | Group selected tasks by local checkpoint stage for today. |
| `ws recall "QUERY"` | Find literal text in knowledge notes and print matching paths and line numbers. |
| `ws run handoff ID` | Recover the task, checkpoint history and next step after an interruption. |
| `ws visibility ID` | Show a read-only, redacted task progress and blocker summary (supports `--json`). |
| `ws brief [--base REF]` | Generate a 1-screen risk-ranked Markdown PR Brief for the current branch diff (default `origin/main`). |
| `ws lint`, `ws types`, `ws test` | Run [native checks](verification.md) for the caller or add `--project ID`. |
| `ws guard [--staged \| --delivery \| --pr \| --merge] [--base REF] [--repo PATH]` | Run deterministic [workspace guardrails](verification.md#workspace-guardrails) (skills, checks, Git/branch/PR rules, security, docs, context budgets, lifecycle evidence and pre-merge readiness with exact 40-char SHA). |
| `ws check [--project ID \| --changed [--base SHA]]` | Run live preflight and acceptance, one project suite, or changed-path checks. |
| `ws run check` | Run live preflight, then acceptance in disposable repositories. |
| `ws remote ID REVISION` | Read the committed task heading locally if the full SHA matches HEAD. Try `ws remote P3-001 "$(git rev-parse HEAD)"`. |
| `ws combine BASE LEFT RIGHT` | Merge two trusted writer commits in a temporary clone and run full verification. Supply three full commit SHAs. |
| `ws skills [list \| check \| new NAME ...]` | List registered workspace skills, validate cross-client adapters offline, or scaffold a new skill from [config/skills.json](../config/skills.json). |

- No arguments show a dashboard with usage hints, even if health is degraded. `help`, `-h` and `--help` print usage. Invalid commands, arguments and IDs return 2. Operational failures return 1. Success returns 0.
- The caller directory selects project context only. Registration requires an exact Git root match. All workspace commands stay anchored to this checkout.
- `morning`, `check`, `handoff ID` and `tasks` alias the original routines and task list. `doctor` diagnoses health, `projects` lists the registry, and `version` identifies the CLI.
  See [maintenance warnings](#maintenance-warnings) for doctor coverage.
- `add TITLE` allocates a P0 task. Numeric IDs select that same P0 queue. `start`, `blocked` and `done` require an ID and evidence. Done records verification only. Review and owner acceptance remain separate.
- `--json` as the first argument requests one JSON result. `context`, `commands` and `handoff ID` expose structured state, discovery and recovery. `deliver` prints the delivery skill without taking external action.
- `status` reports workspace branch and revision, clean or dirty state and live health including registered clones. Missing clones fail health. Status and inspection commands leave workspace files unchanged.
- `task create ID TITLE` exclusively creates a shareable Markdown task from the template. Use P followed by a nonnegative phase number without leading zeros, or an uppercase ASCII project prefix. Append a hyphen and three ASCII digits, as in P0-001, P8-001, P12-003 or OSRS-005. New phases need no registration. Numeric shortcuts still select P0. Hosted title lookup remains limited to phase IDs. Keep private material outside these records.
- `task list [--all]` shows active task IDs, stages and titles across root `tasks/` and any registered repository's optional `tasks/` directory (add `--all` to include accepted and delivered records; duplicate task IDs across directories fail closed). `task show ID` displays the record and local checkpoint. `task next ID` reports the next permitted step without executing it.
- `task EVENT ID EVIDENCE` records start, fail, block, resume, verify, review or accept through the [existing loop](../workflows/development-loop.md). Use resume only after resolving a block. Verification and review require real evidence. These commands record human or agent decisions and confer no authority.
- `run morning` checks status then lists tasks. `run check` runs live preflight then disposable acceptance. `run handoff ID` shows the task, history and next step. Routines stop on failure and accept no arbitrary shell commands.

Checkpoints are machine-local. A ready stage means no local progress was recorded. Compare the task with [durable progress](../planning/current.md) and the actual diff before acting. Use one writer. Never repeat an external effect based solely on a checkpoint.

Agents can inspect `ws --json commands`, then `ws --json context`, `ws --json tasks` and `ws --json handoff P2-011`. The schema 1 envelope contains `schema`, `ok`, `code`, `data` and `error` (see [JSON contracts and field ownership](json-contracts.md)). The exit status matches `code`. Text-oriented commands return `data.output`. Handoff includes the local record, stage, failure count, history and next step. Keep local paths, titles and evidence private. JSON is an output mode and still executes requested mutations.

## Example working day

Choose an unused ID. Replace the example title and evidence with your own. These commands create a Markdown file and local progress.

```bash
python scripts/ws.py run morning
python scripts/ws.py task create P2-101 "Check workspace links"
python scripts/ws.py task start P2-101 "Reviewed baseline and scoped the change"
python scripts/ws.py task next P2-101
```

Edit the task with actual next actions and checks. After an interruption, run `python scripts/ws.py run handoff P2-101`. Inspect Git status and the recorded evidence. After completing the work, run `python scripts/ws.py run check`. Record a passing result with `task verify` and obtain independent review before recording `task review`. Stop for human acceptance. Record the owner's decision in planning. Only after approval, use `task accept ID EVIDENCE` to close the local checkpoint. It cannot grant authorization or reopen a task.

If a check fails, record `task fail` with a diagnosis. Three failures block progress. Use `task block` for an external dependency. Record the resolution with `task resume` only when authorized. The failure count persists.

## Portable handoffs

Read `ws --json handoff ID` before resuming. The tracked task records the outcome. The optional [handoff](../templates/handoff.md) carries the current work between clients. Keep one writer and save it beside the task as `tasks/ID-handoff.md`. Keep local paths, credentials and private transcripts out of both files.

Use one unindented line per field with the exact spelling below. If both files name a field, keep its value identical except for Evidence, which combines the two records.

| Field | Meaning |
| --- | --- |
| `Status` | Task status such as planned, active, blocked or complete. Closing requires an Evidence line in the task. |
| `Acceptance` | Task only. Review writes `pending`. Explicit owner acceptance writes `recorded`. Both prevent restart in another checkout. |
| `Repository` | A registered path such as `repo/osrs-market-suite` or `.` for this workspace. |
| `Revision` | Full 40-character commit SHA. A delivered revision must be in current history. A handoff must match HEAD, allowing a workspace change confined to this task and handoff. |
| `Evidence` | What was checked and where to verify it. |
| `Local edits` | Unpublished work to recover, or `none`. |
| `Pending approval` | Decision still needed, or `none`. |
| `Next` | First safe action once dependencies and permissions are confirmed. |

The handoff requires all fields except Status and Acceptance. Share the updated task when transferring reviewed work, even without a handoff file. Review and acceptance write only the marker to Markdown. Evidence supplied to the command stays in the local checkpoint. A fresh clone honors the marker but cannot accept on behalf of the reviewing checkout. Resolve any separate pending approvals before recording acceptance there.

After confirming edits are recovered and permission is granted, update the record before advancing. Missing revisions, conflicting fields and outstanding gates prevent forward progress. You can still record a failure or block. A task file cannot grant authority.

The task and checkpoint are separate files. A failed checkpoint replacement rolls back the marker if the task is unchanged. After a power loss, compare the local history with the owner's decision. If the checkpoint still awaits acceptance but the marker says recorded, restore `Acceptance: pending` and retry acceptance only with verified owner evidence.

Schema 1 retains `stage` for local checkpoint state. A missing checkpoint has `checkpoint_present: false` and a default stage of `ready`. Use `group` and `next` for planning. In addition to local stages, `delivered` means the task already records completion, `review-needed` flags a discrepancy or gate, and `recover` means portable progress exists without a local checkpoint. Check the evidence and authorization before using `ws start ID "recovery evidence"` to establish a local checkpoint. A blocked local checkpoint still requires `task resume`.

Handoff and show return the task in `record`, optional note in `handoff`, local `history`, and separate `outcome`, `evidence`, `repository`, `revision`, `warnings`, `pending_approval` and `recorded_next` fields. Treat recorded steps as context. Check the live diff and follow any gate in `next` first.

## Housekeeping

Use `ws housekeeping` before a release or after merging work. It checks the workspace and every registered clone. It never fetches, prunes, deletes, stages or runs discovered executables. A missing clone or invalid registry fails the initial health check. Run `ws doctor` for diagnostics.

- The default report uses cached Git refs. It shows current branches, revisions, tags at HEAD, local edits, upstream differences, merged branches, extra worktrees and stashes. A merged branch can still be in use. Check ownership before cleanup.
- The report also flags completed handoffs, overdue reviews, loose top-level scratch entries and tracked Windows executables. In Cargo (`target/{debug,release}/`) and Go (`bin/`) projects, a local executable older than a tracked build input is a hint to verify the build, and a `bin/` executable with no matching `cmd/` package is flagged as potentially obsolete. Timestamps cannot prove which source was compiled.
- `ws housekeeping --remote` queries the configured Git remotes with `git ls-remote` using existing Git access. Only use this option in trusted checkouts. The report compares advertised heads to standard tracking refs without updating them. A missing head may reflect limited visibility. Hosted CI and release checks remain manual.
- `ws --json housekeeping [--remote]` returns the standard envelope. Inspect `data.repositories` by relative path, `data.findings` for workspace items and `data.finding_count` for the combined total. Findings leave exit status zero. Check `data.complete` for partial comparisons and each repository's `comparison.error` for unavailable remotes or unsupported mappings. Offline reports have a null `comparison`.

Housekeeping checks task evidence against local checkpoints and flags task scratch folders missing README.md. For open tasks without an approval gate, it looks for matching GitHub PR links in evidence using the latest 200 first-parent subjects on the cached default branch. Standard GitHub HTTPS and SSH remotes and merge or squash subjects are supported. This heuristic can miss custom subjects and older merges. Confirm findings on GitHub before changing task state.

Online results include `comparison.missing_merged`, the subset of absent tracking tips contained in the default branch when its advertised and cached tips agree. An empty list does not establish that the cache is current. Use the [housekeeping guide](../workflows/housekeeping.md) to evaluate findings.

## Maintenance warnings

`ws doctor` uses local state only. It prints local Python, Git and optional GitHub CLI (`gh`) versions without querying remote hosts or credentials; missing or broken `gh` never fails preflight. Warnings appear in plain output and in the JSON output text. They leave the preflight exit status unchanged. Follow the [closeout steps](../workflows/execution.md#close-the-work) before acting.

- **Git** checks branches with commits on both sides of their tracking ref. It compares the workspace with cached `origin/main` and each registered clone with its configured remote and default branch. It flags changed paths matching upstream, including byte-identical untracked additions up to 1 MiB. It skips conflicting staged versions.
- **Worktrees** are candidates when the linked branch tip is reachable from the default branch. This can include new branches and miss squash merges. Check ownership, local edits and ignored files separately.
- **Records** use an explicit `Review by: YYYY-MM-DD` line in top-level task or planning Markdown files. Dates before local today are overdue. A matching `ID-handoff.md` warrants review when the task has `Status: complete`, `Status: done`, `Status: accepted` or an accepted local checkpoint. A document field never grants approval.
- **Actions** checks weekly updates, release comments, pinned references and `push:` tag triggers in the [standard](principles.md#github-actions-maintenance) block-style YAML. Review runtime compatibility and other layouts manually.

Cached refs can be stale. Refresh them before deciding what to keep. Doctor never fetches, merges or deletes anything.
