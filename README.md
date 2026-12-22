# Personal agentic workspace

Start with the [current milestone](planning/current.md), [roadmap](planning/roadmap.md) and [verification guide](docs/verification.md). Run `bash scripts/verify.sh acceptance` to exercise a disposable copy with synthetic repositories. Use the [development loop](workflows/development-loop.md) to resume approved work.

Open this directory in Git Bash and launch Codex here so it can discover the workspace skills. Other agents can read [AGENTS.md](AGENTS.md) and follow the same Markdown workflows. A session started inside a separate project may only see that project's instructions.

## Quick start

Open Git Bash on Windows or Bash on Linux at the workspace root. The CLI requires Git and Python 3.10+. Run `bash scripts/ws help` directly or define this shortcut for the current shell session.

```bash
ws() { bash scripts/ws "$@"; }
ws help
ws run morning
ws plan P4-001 P5-001
ws recall "personal state"
ws run handoff P2-001
```

## `ws` command reference

Examples use the shortcut above. You can replace `ws` with `bash scripts/ws` in any command.

| Command | What it does |
| --- | --- |
| `ws help` | Show usage. Running `ws` alone also works. |
| `ws status` | Show branch, revision, local changes and registered project health. |
| `ws run morning` | Check status and list tasks. |
| `ws plan ID [ID ...]` | Group selected tasks by local checkpoint stage for today. |
| `ws recall "QUERY"` | Find literal text in knowledge notes and print matching paths and line numbers. |
| `ws run handoff ID` | Recover the task, checkpoint history and next step after an interruption. |
| `ws run check` | Run live preflight, then acceptance in disposable repositories. |
| `ws remote ID REVISION` | Read the committed task heading locally if the full SHA matches HEAD. Try `ws remote P3-001 "$(git rev-parse HEAD)"`. |
| `ws combine BASE LEFT RIGHT` | Merge two trusted writer commits in a temporary clone and run full verification. Supply three full commit SHAs. |

See [workspace operations](docs/operations.md) for GitHub mobile lookup and parallel integration. The [audit guide](automations/README.md) covers the optional weekly check.

### Manage tasks

Use an unused ID from `P0-000` through `P7-999`. Task files in `tasks/` are shareable. Keep personal tasks in `private/`. Checkpoint history stays local in `scratch/`, so compare it with [durable progress](planning/current.md) when switching machines.

| Command | What it does |
| --- | --- |
| `ws task list` | List IDs, stages and titles. |
| `ws task create ID "TITLE"` | Create a Markdown task from the template without overwriting an existing file. |
| `ws task show ID` | Display the task and local checkpoint. |
| `ws task next ID` | Show the next permitted step without executing it. |

For example, to start a new task, first check that `P2-101` is available. These commands create a file and record progress.

```bash
ws task list
ws task create P2-101 "Check workspace links"
ws task start P2-101 "Reviewed the task scope and current Git status"
ws task next P2-101
```

Use `ws task EVENT ID "EVIDENCE"` to record each step. Replace `EVENT` with one of the following and quote the actual evidence.

| Event | When to record it |
| --- | --- |
| `start` | You checked the baseline and began work. |
| `fail` | A check failed or review found a defect. Three failures block the task. |
| `block` | Work must pause for a dependency or approval. |
| `resume` | The blocker is resolved and required approval is in place. The failure count persists. |
| `verify` | The required checks passed. Include the results. |
| `review` | Independent review cleared the work. The task now awaits acceptance. |
| `accept` | The owner approved the work. Record that decision to close the task. |

See the [command guide](docs/commands.md) for recovery and the [development loop](workflows/development-loop.md) for review gates.

## Skills and workflows

- Check the workspace with [workspace-audit](.agents/skills/workspace-audit/SKILL.md) or run the health command below.
- Follow [task execution](workflows/execution.md) and use [session-handoff](.agents/skills/session-handoff/SKILL.md) to resume later.
- Use [project-bootstrap](.agents/skills/project-bootstrap/SKILL.md) to onboard projects. Run project commands inside their own roots. Use [code-review](.agents/skills/code-review/SKILL.md) for a diff or follow [parallel review](workflows/parallel-review.md) for multiple reviewers.
- Use [research](.agents/skills/research/SKILL.md) for a sourced report. Link reusable conclusions in the [knowledge index](knowledge/index.md). The knowledge folder can later serve as an Obsidian vault. Links outside it may require opening the workspace root.
- Keep repeatable commands in scripts and describe triggers in [automations](automations/README.md). Nothing runs on a schedule by default.

## Restore on another machine

With Git and Bash available, clone the reviewed workspace revision into a new location using your trusted remote. From that clone run

```bash
bash scripts/bootstrap.sh
```

This creates missing local directories, including empty note categories. Restore each [registered project](config/repos.yaml) independently at its listed path using your own trusted clone URL. Restore local-only files separately from secure backups. Never clone over an existing directory. Then run

```bash
bash scripts/health-check.sh
git status --short
git -C repo/osrs-price-forecaster status --short
```

The offline check requires each registered clone and its remote-tracking default branch. Keep the registry in the exact three-line entry format shown, with simple names and no URLs, comments or blank lines. Repeat checks after moving projects or changing defaults.

## Maintenance

Review open tasks and stale knowledge when resuming work. Inspect staged paths and diffs separately in each repository before committing. The workspace excludes projects, worktrees, scratch output and private data from its history. Ignore rules provide no encryption and cannot protect already tracked files. Keep credentials outside the workspace and machine overrides in `config/local.yaml`.
