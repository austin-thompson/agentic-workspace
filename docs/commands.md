# Workspace command contract

Run `bash scripts/ws` from the workspace root using Git Bash or Linux and Python 3.10+. An explicit path to the script works from other directories. No installation is needed for this form. GitHub CLI (`gh`) is optional and used only for hosted PR workflows; offline workspace commands and tests run without it.

## Setup and removal

Use a trusted checkout. Run `python scripts/setup_ws.py` on Windows or `python3 scripts/setup_ws.py` on Linux and WSL. Windows installs Git Bash, PowerShell and command prompt launchers in `%LOCALAPPDATA%\agentic-workspace\bin` and appends that directory to the user PATH if needed. Restart the terminal application to inherit changes. Linux installs a Bash wrapper in `~/.local/bin`. If needed, add `export PATH="$HOME/.local/bin:$PATH"` to your own login configuration. Install WSL separately from Windows.

Repeat setup to check the installation. Append `--remove` to remove matching wrappers before moving the checkout. The Windows installer removes only its own PATH entry. Use `--bin DIRECTORY` to create or remove wrappers without updating PATH. Setup refuses conflicting files. Use `Get-Command ws -All` or `type -a ws` to diagnose shadowing. If PowerShell policy disallows scripts, use `ws.cmd` or Git Bash.

Optional completion for a trusted session uses `source <(ws completion bash)` in Bash or `ws completion powershell | Out-String | Invoke-Expression` in PowerShell. Neither edits a profile. Set `NO_COLOR=1` to disable dashboard color.

## Commands and agent interface

- No arguments show a dashboard with usage hints, even if health is degraded. `help`, `-h` and `--help` print usage. Invalid commands, arguments and IDs return 2. Operational failures return 1. Success returns 0.
- The caller directory selects project context only. Registration requires an exact Git root match. All workspace commands stay anchored to this checkout.
- `morning`, `check`, `handoff ID` and `tasks` alias the original routines and task list. `doctor` diagnoses health, `projects` lists the registry, and `version` identifies the CLI.
  See [maintenance warnings](#maintenance-warnings) for doctor coverage.
- `add TITLE` allocates a P0 task. Numeric IDs select that same P0 queue. `start`, `blocked` and `done` require an ID and evidence. Done records verification only. Review and owner acceptance remain separate.
- `--json` as the first argument requests one JSON result. `context`, `commands` and `handoff ID` expose structured state, discovery and recovery. `deliver` prints the delivery skill without taking external action.
- `status` reports workspace branch and revision, clean or dirty state and live health including registered clones. Missing clones fail health. Status and inspection commands leave workspace files unchanged.
- `task create ID TITLE` exclusively creates a shareable Markdown task from the template. Use IDs P0-000 through P7-999. Keep private material outside these records. Edit the Markdown to record criteria and next actions.
- `task list` shows task IDs, stages and titles. `task show ID` displays the record and local checkpoint. `task next ID` reports the next permitted step without executing it.
- `task EVENT ID EVIDENCE` records start, fail, block, resume, verify, review or accept through the [existing loop](../workflows/development-loop.md). Use resume only after resolving a block. Verification and review require real evidence. These commands record human or agent decisions and confer no authority.
- `run morning` checks status then lists tasks. `run check` runs live preflight then disposable acceptance. `run handoff ID` shows the task, history and next step. Routines stop on failure and accept no arbitrary shell commands.

Checkpoints are machine-local. A ready stage means no local progress was recorded. Compare the task with [durable progress](../planning/current.md) and the actual diff before acting. Use one writer. Never repeat an external effect based solely on a checkpoint.

Agents can inspect `ws --json commands`, then `ws --json context`, `ws --json tasks` and `ws --json handoff P2-011`. The schema 1 envelope contains `schema`, `ok`, `code`, `data` and `error`. The exit status matches `code`. Text-oriented commands return `data.output`. Handoff includes the local record, stage, failure count, history and next step. Keep local paths, titles and evidence private. JSON is an output mode and still executes requested mutations.

## Example working day

Choose an unused ID. Replace the example title and evidence with your own. These commands create a Markdown file and local progress.

```bash
bash scripts/ws run morning
bash scripts/ws task create P2-101 "Check workspace links"
bash scripts/ws task start P2-101 "Reviewed baseline and scoped the change"
bash scripts/ws task next P2-101
```

Edit the task with actual next actions and checks. After an interruption, run `bash scripts/ws run handoff P2-101`. Inspect Git status and the recorded evidence. After completing the work, run `bash scripts/ws run check`. Record a passing result with `task verify` and obtain independent review before recording `task review`. Stop for human acceptance. Record the owner's decision in planning. Only after approval, use `task accept ID EVIDENCE` to close the local checkpoint. It cannot grant authorization or reopen a task.

If a check fails, record `task fail` with a diagnosis. Three failures block progress. Use `task block` for an external dependency. Record the resolution with `task resume` only when authorized. The failure count persists.

## Maintenance warnings

`ws doctor` uses local state only. It prints local Python, Bash, Git and optional GitHub CLI (`gh`) versions without querying remote hosts or credentials; missing or broken `gh` never fails preflight. Warnings appear in plain output and in the JSON output text. They leave the preflight exit status unchanged. Follow the [closeout steps](../workflows/execution.md#close-the-work) before acting.

- **Git** checks branches with commits on both sides of their tracking ref. It compares the workspace with cached `origin/main` and each registered clone with its configured remote and default branch. It flags changed paths matching upstream, including byte-identical untracked additions up to 1 MiB. It skips conflicting staged versions.
- **Worktrees** are candidates when the linked branch tip is reachable from the default branch. This can include new branches and miss squash merges. Check ownership, local edits and ignored files separately.
- **Records** use an explicit `Review by: YYYY-MM-DD` line in top-level task or planning Markdown files. Dates before local today are overdue. A matching `ID-handoff.md` warrants review when the task has `Status: complete`, `Status: done`, `Status: accepted` or an accepted local checkpoint. A document field never grants approval.
- **Actions** checks weekly updates, release comments and pinned references in the [standard](principles.md#github-actions-maintenance) block-style YAML. Review runtime compatibility and other layouts manually.

Cached refs can be stale. Refresh them before deciding what to keep. Doctor never fetches, merges or deletes anything.
