# Workspace command contract

Run `bash scripts/ws` from the workspace root using Git Bash or Linux and Python 3.10+. An explicit path to the script works from other directories. No installation is needed.

- No arguments, `help`, `-h` and `--help` print usage. Invalid commands, arguments and IDs return 2. Operational failures return 1. Success returns 0.
- `status` reports workspace branch and revision, clean or dirty state and live health including registered clones. Missing clones fail health. Status and inspection commands leave workspace files unchanged.
- `task create ID TITLE` exclusively creates a shareable Markdown task from the template. Use IDs P0-000 through P7-999. Keep private material outside these records. Edit the Markdown to record criteria and next actions.
- `task list` shows task IDs, stages and titles. `task show ID` displays the record and local checkpoint. `task next ID` reports the next permitted step without executing it.
- `task EVENT ID EVIDENCE` records start, fail, block, resume, verify or review through the [existing loop](../workflows/development-loop.md). Use resume only after resolving a block. Verification and review require real evidence. These commands record human or agent decisions and confer no authority.
- `run morning` checks status then lists tasks. `run check` runs live preflight then disposable acceptance. `run handoff ID` shows the task, history and next step. Routines stop on failure and accept no arbitrary shell commands.

Checkpoints are machine-local. A ready stage means no local progress was recorded. Compare the task with [durable progress](../planning/current.md) and the actual diff before acting. Use one writer. Never repeat an external effect based solely on a checkpoint.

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
