# agent-workspace
.

## Personal agentic workspace

Start with the [current milestone](planning/current.md), [roadmap](planning/roadmap.md) and [verification guide](docs/verification.md). Run `bash scripts/verify.sh acceptance` to exercise a disposable copy with synthetic repositories. Use the [development loop](workflows/development-loop.md) to resume approved work.

Open this directory in Git Bash and launch Codex here so it can discover the workspace skills. Other agents can read [AGENTS.md](AGENTS.md) and follow the same Markdown workflows. A session started inside a separate project may only see that project's instructions.

### Daily use

See [workspace operations](docs/operations.md) for mobile lookup, decision recovery, daily planning and two-writer integration. The [audit guide](automations/README.md) explains the optional weekly check.

From Git Bash or Linux, run the [workspace commands](docs/commands.md) with Python 3.10+ available.

```bash
bash scripts/ws help
bash scripts/ws run morning
bash scripts/ws run handoff P2-001
bash scripts/ws run check
```

- Check the workspace with [workspace-audit](.agents/skills/workspace-audit/SKILL.md) or run the health command below.
- Copy the [task template](templates/task.md) to `tasks/topic.md`, then follow [task execution](workflows/execution.md). Keep personal tasks in `private/`. Use [session-handoff](.agents/skills/session-handoff/SKILL.md) to resume later.
- Use [project-bootstrap](.agents/skills/project-bootstrap/SKILL.md) to onboard projects. Run project commands inside their own roots. Use [code-review](.agents/skills/code-review/SKILL.md) for a diff or follow [parallel review](workflows/parallel-review.md) for multiple reviewers.
- Use [research](.agents/skills/research/SKILL.md) for a sourced report. Link reusable conclusions in the [knowledge index](knowledge/index.md). The knowledge folder can later serve as an Obsidian vault. Links outside it may require opening the workspace root.
- Keep repeatable commands in scripts and describe triggers in [automations](automations/README.md). Nothing runs on a schedule by default.

### Restore on another machine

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

### Maintenance

Review open tasks and stale knowledge when resuming work. Inspect staged paths and diffs separately in each repository before committing. The workspace excludes projects, worktrees, scratch output and private data from its history. Ignore rules provide no encryption and cannot protect already tracked files. Keep credentials outside the workspace and machine overrides in `config/local.yaml`.
