# Personal agentic workspace

Start with the [current milestone](planning/current.md), [roadmap](planning/roadmap.md) and [verification guide](docs/verification.md). Run `bash scripts/verify.sh acceptance` to exercise a disposable copy with synthetic repositories. Use the [development loop](workflows/development-loop.md) to resume approved work.

Launch Codex, Gemini CLI or Claude Code from the workspace root. [GEMINI.md](GEMINI.md) and [CLAUDE.md](CLAUDE.md) import [AGENTS.md](AGENTS.md). If automatic discovery is unavailable, read AGENTS.md and its linked preferences directly. For a separate clone, also read its project instructions. A session launched inside that clone may miss the workspace rules.

Run `ws --json context`, `ws --json commands` and `ws --json handoff ID` to resume. Without automatic skill discovery, read the relevant Markdown under `.agents/skills/` and [task execution](workflows/execution.md). Each client uses its own sign-in and permissions. See the [walkthrough](tests/scenarios/acceptance.md) before claiming client compatibility.

## Quick start

From this checkout, run `bash scripts/ws` with Git Bash or Linux Bash and Python 3.10+. Install GitHub CLI (`gh`) and sign in with `gh auth login` only when asking an agent to inspect, open, check or merge hosted pull requests. Offline workspace commands, restores and verification do not require `gh`. To use `ws` from any directory, run the setup command for each environment once.

| Environment | Command from the workspace root |
| --- | --- |
| Windows PowerShell or Git Bash | `python scripts/setup_ws.py` |
| Ubuntu WSL or Linux | `python3 scripts/setup_ws.py` |

Start a new login shell after setup. Windows uses a dedicated user PATH entry. Linux uses `~/.local/bin`, which must be on PATH. The launchers follow this checkout, including branch changes. Remove the old session shortcut with `unset -f ws` in Bash if needed. See [setup and removal](docs/commands.md) before moving the checkout.

```bash
ws
ws help tasks
ws morning
ws plan P4-001 P5-001
ws recall "personal state"
ws handoff P2-001
```

## `ws` command reference

Without setup, replace `ws` with `bash scripts/ws` at the root. Tasks always belong to the workspace. The dashboard recognizes registered project subdirectories and labels unrelated Git repositories without registering them.

| Command | What it does |
| --- | --- |
| `ws` | Show branch, health, active project, task counts and command hints. |
| `ws help [TOPIC]` | Show usage or focused help. |
| `ws projects` | List registered projects and mark the active one. |
| `ws doctor` | Report dependencies and run preflight. |
| `ws housekeeping [--remote]` | [Review cleanup candidates](workflows/housekeeping.md) offline or compare live Git branches. |
| `ws version` | Show CLI version. |
| `ws tasks`, `ws morning`, `ws check`, `ws handoff ID` | Short forms of task list and named routines. |
| `ws --json context` | Read machine-readable caller and workspace context. |
| `ws --json commands` | Discover arguments, task events and stages. |
| `ws deliver` | Print the [delivery skill](.agents/skills/deliver/SKILL.md). |
| `ws status` | Show branch, revision, local changes and registered project health. |
| `ws run morning` | Check status and list tasks. |
| `ws plan ID [ID ...]` | Group selected tasks by local checkpoint stage for today. |
| `ws recall "QUERY"` | Find literal text in knowledge notes and print matching paths and line numbers. |
| `ws run handoff ID` | Recover the task, checkpoint history and next step after an interruption. |
| `ws lint`, `ws types`, `ws test` | Run [native checks](docs/verification.md) for the caller or add `--project ID`. |
| `ws check --project ID` | Run lint, types and tests for one trusted project. |
| `ws run check` | Run live preflight, then acceptance in disposable repositories. |
| `ws remote ID REVISION` | Read the committed task heading locally if the full SHA matches HEAD. Try `ws remote P3-001 "$(git rev-parse HEAD)"`. |
| `ws combine BASE LEFT RIGHT` | Merge two trusted writer commits in a temporary clone and run full verification. Supply three full commit SHAs. |

See [workspace operations](docs/operations.md) for GitHub mobile lookup and parallel integration. The [audit guide](automations/README.md) covers the optional weekly check.

### Manage tasks

Use `ws add "Review docs"` for a fresh shareable task. If the result is `P0-014`, use `ws start 14 "Baseline checked"`, `ws blocked 14 "Waiting for access"` or `ws done 14 "Tests passed"` as appropriate. Resume blocked tasks first. Done records verification and leaves the review and owner gates in place.

Use an unused phase ID from `P0-000` through `P7-999` or a project ID such as `OSRS-005`. Task files in `tasks/` are shareable. Keep personal tasks in `private/`. Checkpoint history stays local in `scratch/`. Check [handoff evidence](docs/commands.md#portable-handoffs) before acting on another machine.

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

In a fresh Codex session at this root, request `$deliver` with the goal and boundaries. For example, “Use $deliver to implement the approved phases, review, push a PR and merge after checks pass. Ask about material architecture decisions.” The skill uses the permissions in the current request. Running `ws deliver` only displays its instructions.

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
git -C repo/osrs-market-suite status --short
```

The offline check requires each registered clone and its remote-tracking default branch. Install Python 3.10+ for `ws` and `scripts/verify.sh`, and optional `gh` authentication only before hosted PR delivery. Keep the registry in the exact three-line entry format shown, with simple names and no URLs, comments or blank lines. Repeat checks after moving projects or changing defaults.

## Maintenance

Review open tasks and stale knowledge when resuming work. Inspect staged paths and diffs separately in each repository before committing. The workspace excludes projects, worktrees, scratch output and private data from its history. Ignore rules provide no encryption and cannot protect already tracked files. Keep credentials outside the workspace and machine overrides in `config/local.yaml`.

## License

Licensed under the [MIT License](LICENSE).
