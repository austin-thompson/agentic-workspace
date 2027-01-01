# Personal agentic workspace

Coordinate engineering, tasks and verification across standalone project clones.

## Getting started

Core workspace operations require only Git and Python 3.10+ (`python` on Windows, `python3` on Linux/WSL). Optional Bash shims (`bash scripts/ws`) wrap the same Python entry points.

**Setting up a new machine?** Follow the ordered [fresh-machine setup guide](docs/setup.md) — or launch your coding agent at this root and ask it to `Follow docs/setup.md`.

### Quick new-machine checklist

From a fresh clone of this repository in Git Bash on Windows or Bash on macOS and Linux (`python3` on Linux/WSL):

```bash
# 1. Create local directories, enable fetch.prune and clone missing repos in config/repos.yaml
python scripts/bootstrap.py --clone

# 2. (Optional) Install global `ws` launcher on user PATH, then restart your terminal
python scripts/setup_ws.py

# 3. Verify layout, Git boundaries and registered clones
ws doctor
ws morning
```

- Bare `python scripts/bootstrap.py` stays strictly offline (local directories + root `fetch.prune` only) when you prefer to clone registered projects manually.
- Without `setup_ws.py`, replace `ws` with `python scripts/ws.py` (`python3` on Linux) or `bash scripts/ws` from the workspace root. Run `python scripts/health_check.py` directly if `ws` is not installed.
- Install GitHub CLI (`gh`) and sign in with `gh auth login` only when asking an agent to inspect, open, check or merge hosted pull requests (or when using `gh-dash`).
- Optional per-repo toolchains for native checks (such as `.venv` with `requirements-checks.txt`) are cataloged in [config/checks.json](config/checks.json) and covered in [docs/setup.md](docs/setup.md).
- On Windows, `setup_ws.py` installs PowerShell (`ws.ps1`), Command Prompt (`ws.cmd`) and Bash (`ws`) launchers under `%LOCALAPPDATA%\agentic-workspace\bin`. Linux/WSL installs `~/.local/bin/ws` (must be on PATH; install WSL separately from Windows). See [setup and removal](docs/commands.md#setup-and-removal) before moving the checkout.

### Launching agents and resuming work

Start with the [current milestone](planning/current.md) and [roadmap](planning/roadmap.md). Use the [development loop](workflows/development-loop.md) to resume approved work.

Launch Codex, Gemini CLI or Claude Code from the workspace root. [GEMINI.md](GEMINI.md) and [CLAUDE.md](CLAUDE.md) import [AGENTS.md](AGENTS.md). If automatic discovery is unavailable, read AGENTS.md and its linked preferences directly. For a separate clone, also read its project instructions. A session launched inside that clone may miss the workspace rules.

Run `ws --json context`, `ws --json commands` and `ws --json handoff ID` to resume. Without automatic skill discovery, read the relevant Markdown under `.agents/skills/` and [task execution](workflows/execution.md). Each client uses its own sign-in and permissions. See the [walkthrough](tests/scenarios/acceptance.md) before claiming client compatibility.

## `ws` command reference

Running `ws` (or `python scripts/ws.py`) with no arguments shows the dashboard with branch, workspace health, active project and task counts. Use `ws projects` to list registered clones. Workspace and cross-repo tasks live in root `tasks/`; single-repo tasks may live in a registered project's own `tasks/` directory. The dashboard recognizes registered project subdirectories and labels unrelated Git repositories without registering them.

| Command | What it does |
| --- | --- |
| `ws morning` | Check workspace status and list tasks. |
| `ws status` | Show workspace branch, revision and registered clone health. |
| `ws tasks` | List tasks and their current stages. |
| `ws handoff ID` | Recover progress and the next step for a task. |
| `ws doctor` | Check dependencies and run preflight. |
| `ws guard` | Run deterministic guardrails (skills, checks, branch/PR rules, security, docs and context budgets). |
| `ws skills [check]` | List registered skills or validate cross-client adapters offline. |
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

- Check the workspace with [workspace-audit](.agents/skills/workspace-audit/SKILL.md) or run `python scripts/health_check.py`.
- Check a single registered child repository with [repo-audit](.agents/skills/repo-audit/SKILL.md) (`/repo-audit` in Claude Code or `$repo-audit` in Codex).
- Run [simplify](.agents/skills/simplify/SKILL.md) (`/simplify` in Claude Code or `$simplify` in Codex) before closing new features or PRs and read-only during audits.
- Run [autopsy](.agents/skills/autopsy/SKILL.md) (`/autopsy` in Claude Code or `$autopsy` in Codex) for a read-only retrospective on a completed task, delivery or incident.
- Run [diagnose](.agents/skills/diagnose/SKILL.md) (`/diagnose`) for an independent read-only root-cause diagnosis on a persistent bug or stuck debugging loop, and [critique](.agents/skills/critique/SKILL.md) (`/critique`) to challenge a proposed design or plan before building.
- Run [recall](.agents/skills/recall/SKILL.md) (`/recall` in Claude Code or `$recall` in Codex) to summarize recent conversations, decisions and active work across a configurable lookback window (default `2d`, accepts hours or days).
- Follow [task execution](workflows/execution.md) and use [session-handoff](.agents/skills/session-handoff/SKILL.md) to resume later.
- Use [project-bootstrap](.agents/skills/project-bootstrap/SKILL.md) to onboard projects. Run project commands inside their own roots. Use [code-review](.agents/skills/code-review/SKILL.md) for a diff or follow [parallel review](workflows/parallel-review.md) for multiple reviewers and workspace-owned OpenCode slash commands (`.opencode/commands/`).
- Use [research](.agents/skills/research/SKILL.md) for a sourced report. Link reusable conclusions in the [knowledge index](knowledge/index.md). The knowledge folder can later serve as an Obsidian vault. Links outside it may require opening the workspace root.
- Keep repeatable commands in scripts and describe triggers in [automations](automations/README.md). Nothing runs on a schedule by default.

## Maintenance

Review open tasks and stale knowledge when resuming work. Inspect staged paths and diffs separately in each repository before committing. The workspace excludes projects, worktrees, scratch output and private data from its history. Ignore rules provide no encryption and cannot protect already tracked files. Keep credentials outside the workspace and machine overrides in `config/local.yaml`. Keep [config/repos.yaml](config/repos.yaml) in the exact three-line entry format with simple names and no URLs, comments or blank lines.

## Verify

Run `python -B tests/integration/verify.py acceptance` (`python3` on Linux, or `bash scripts/verify.sh acceptance`) from the workspace root to exercise a disposable copy with synthetic repositories. See the [verification guide](docs/verification.md) for other checks.

## License

Licensed under the [MIT License](LICENSE).
