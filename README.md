# Personal agentic workspace

Coordinate engineering, tasks and verification across standalone project clones.

## Getting started

From the workspace root, use Git and Python 3.10+ (`python` on Windows, `python3` on Linux). Optional Bash shims (`bash scripts/ws`) wrap the same Python entry points.

```bash
python scripts/ws.py
```

The dashboard shows the current branch, workspace health, active project and task counts. Use `python scripts/ws.py projects` to see registered clones. The launcher is optional.

Start with the [current milestone](planning/current.md), [roadmap](planning/roadmap.md). Use the [development loop](workflows/development-loop.md) to resume approved work.

Launch Codex, Gemini CLI or Claude Code from the workspace root. [GEMINI.md](GEMINI.md) and [CLAUDE.md](CLAUDE.md) import [AGENTS.md](AGENTS.md). If automatic discovery is unavailable, read AGENTS.md and its linked preferences directly. For a separate clone, also read its project instructions. A session launched inside that clone may miss the workspace rules.

Run `ws --json context`, `ws --json commands` and `ws --json handoff ID` to resume. Without automatic skill discovery, read the relevant Markdown under `.agents/skills/` and [task execution](workflows/execution.md). Each client uses its own sign-in and permissions. See the [walkthrough](tests/scenarios/acceptance.md) before claiming client compatibility.

## Optional launcher setup

From this checkout, run `python scripts/ws.py` (`python3` on Linux) with Git and Python 3.10+. Install GitHub CLI (`gh`) and sign in with `gh auth login` only when asking an agent to inspect, open, check or merge hosted pull requests. Offline workspace commands, restores and verification do not require `gh` or Git Bash. To use `ws` from any directory, run the setup command for each environment once.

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

Without setup, replace `ws` with `python scripts/ws.py` (`python3` on Linux) or the optional `bash scripts/ws` shim at the root. Tasks always belong to the workspace. The dashboard recognizes registered project subdirectories and labels unrelated Git repositories without registering them.

| Command | What it does |
| --- | --- |
| `ws morning` | Check workspace status and list tasks. |
| `ws tasks` | List tasks and their current stages. |
| `ws handoff ID` | Recover progress and the next step for a task. |
| `ws doctor` | Check dependencies and run preflight. |
| `ws housekeeping` | Review local cleanup candidates across registered clones. |

See the [full command reference](docs/commands.md#commands-and-agent-interface).

See [workspace operations](docs/operations.md) for GitHub mobile lookup and parallel integration. The [audit guide](automations/README.md) covers the optional weekly check.

### Manage tasks

Use `ws add "Review docs"` for a fresh shareable task. If the result is `P0-014`, use `ws start 14 "Baseline checked"`, `ws blocked 14 "Waiting for access"` or `ws done 14 "Tests passed"` as appropriate. Resume blocked tasks first. Done records verification and leaves the review and owner gates in place.

Use an unused phase ID (`P` followed by a nonnegative phase number and three digits, such as `P0-001` or `P8-001`) or a project ID such as `OSRS-005`. Workspace and active cross-repo tasks live in root `tasks/`; single-repo tasks may live in a registered project's own `tasks/` directory (discovered automatically via `config/repos.yaml`). Delete closed tasks after merging so Git history serves as the archive. Keep personal tasks in `private/`. Checkpoint history stays local in `scratch/`. Check [handoff evidence](docs/commands.md#portable-handoffs) before acting on another machine.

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
- Check a single registered child repository with [repo-audit](.agents/skills/repo-audit/SKILL.md) (`/repo-audit` in Claude Code or `$repo-audit` in Codex).
- Run [simplify](.agents/skills/simplify/SKILL.md) (`/simplify` in Claude Code or `$simplify` in Codex) before closing new features or PRs and read-only during audits.
- Run [autopsy](.agents/skills/autopsy/SKILL.md) (`/autopsy` in Claude Code or `$autopsy` in Codex) for a read-only retrospective on a completed task, delivery or incident.
- Run [recall](.agents/skills/recall/SKILL.md) (`/recall` in Claude Code or `$recall` in Codex) to summarize recent conversations, decisions and active work across a configurable lookback window (default `2d`, accepts hours or days).
- Follow [task execution](workflows/execution.md) and use [session-handoff](.agents/skills/session-handoff/SKILL.md) to resume later.
- Use [project-bootstrap](.agents/skills/project-bootstrap/SKILL.md) to onboard projects. Run project commands inside their own roots. Use [code-review](.agents/skills/code-review/SKILL.md) for a diff or follow [parallel review](workflows/parallel-review.md) for multiple reviewers.
- Use [research](.agents/skills/research/SKILL.md) for a sourced report. Link reusable conclusions in the [knowledge index](knowledge/index.md). The knowledge folder can later serve as an Obsidian vault. Links outside it may require opening the workspace root.
- Keep repeatable commands in scripts and describe triggers in [automations](automations/README.md). Nothing runs on a schedule by default.

## Restore on another machine

With Git and Python 3.10+ available, clone the reviewed workspace revision into a new location using your trusted remote. From that clone run

```bash
python scripts/bootstrap.py
```

This creates missing local directories, including empty note categories. Restore each [registered project](config/repos.yaml) independently at its listed path using your own trusted clone URL. Restore local-only files separately from secure backups. Never clone over an existing directory. Then run

```bash
python scripts/health_check.py
git status --short
git -C repo/osrs-market-suite status --short
```

The offline check requires each registered clone and its remote-tracking default branch. Install optional `gh` authentication only before hosted PR delivery. Keep the registry in the exact three-line entry format shown, with simple names and no URLs, comments or blank lines. Repeat checks after moving projects or changing defaults.

## Maintenance

Review open tasks and stale knowledge when resuming work. Inspect staged paths and diffs separately in each repository before committing. The workspace excludes projects, worktrees, scratch output and private data from its history. Ignore rules provide no encryption and cannot protect already tracked files. Keep credentials outside the workspace and machine overrides in `config/local.yaml`.

## Verify

Run `python -B tests/integration/verify.py acceptance` (`python3` on Linux, or `bash scripts/verify.sh acceptance`) from the workspace root to exercise a disposable copy with synthetic repositories. See the [verification guide](docs/verification.md) for other checks.

## License

Licensed under the [MIT License](LICENSE).
