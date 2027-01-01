# Coordinate parallel review

Agree on scope and authorization. Record the repository, base SHA, target SHA and integration owner. Assign distinct questions such as correctness and test coverage. Read-only reviewers can inspect the same fixed diff. Uncommitted edits require an explicit diff or separate review of the original working tree.

## Role tiers and model routing

Keep role definitions provider- and harness-agnostic. Keep concrete pool-to-role choices in local OpenCode configuration (`~/.config/opencode/`) or local `config/local.yaml` rather than committed workflow docs.

- **Workspace-owned (committed here):** Canonical skills (`.agents/skills/`), skill registry ([config/skills.json](../config/skills.json)), OpenCode explicit-invocation adapters (`.opencode/skills/`), workflows (`workflows/`), and provider-neutral OpenCode slash commands (`.opencode/commands/`: current-session commands including `/autopsy`, `/deliver`, `/recall`, `/simplify`, `/project-bootstrap`, `/repo-audit`, `/workspace-audit`, plus background role commands `/research`, `/xreview`, `/creview`, `/deepreview`, `/diagnose`, `/critique`).
- **Machine-local (outside this repository):** Global session defaults (`/build`, `/plan`), provider-neutral role agents (`~/.config/opencode/agents/{research,reviewer,routine-reviewer,specialist}.md`) bound to local model choices, provider authentication and quota settings.
- **Read-only permission boundary:** Background review, research, diagnosis and critique agents should start from default-deny (`* -> deny`), explicitly allow only `read` (denying `.env*`), `glob`, `grep`, `skill`, narrow read-only `git` inspection (explicitly denying `--output`, `--ext-diff`, `--textconv`, redirections), and deny `external_directory`, `edit`, `execute` and `subagent` (allowing `webfetch`/`websearch` only for `research`). Treat read-only shell rules as defense-in-depth alongside workflow review because `shell` runs with host user authority.

| Role tier | Typical agents | Scope |
| --- | --- | --- |
| Triage / scan | 1–3 fast read-only subagents | Codebase search, link/doc audits, test-log triage, narrow lookups |
| Builder | 1 writer per worktree | Approved implementation, refactoring, test writing |
| Adversary / architect | High-reasoning tier | Architecture/planning, boundary changes, adversarial diff review, diagnosis and design critique |

Skip subagents for small single-file tasks where coordination overhead outweighs the speedup.

## Adversarial review (opt-in, default off)

Adversarial review is **opt-in and defaulted to off** to avoid burning model usage allowance automatically. Run it only when explicitly requested (for example, on high-risk contracts, governance/CI changes, phase gates, or when spending spare allowance from another pool):

- **Independence rule:** When requested, prefer a different model family or harness than the builder when available (rotating across available pools/harnesses). Fall back to a fresh, isolated session with no shared conversation history when only one pool is available.
- **Uniform review contract:** Give every reviewer the exact repository, base SHA, head SHA (or diff), and scope. Require concise findings (<=15 lines for read-only subagents) using `severity | file:line | failure mode | minimal fix`, or an explicit confirmation that no actionable defects were found.

## Isolated writers

For writers, check `git -C repo/NAME worktree list`. From the workspace root use a fresh label and branch for each writer, replacing the uppercase values.

```bash
git -C repo/NAME worktree add -b review/LABEL ../../worktrees/NAME-LABEL BASE_SHA
```

Share file ownership, acceptance checks and a stop condition. Each writer returns paths, diff, test evidence and blockers. The integration owner reconciles overlaps, reviews the combined diff, reruns checks and owns local milestone commits per [Git commit guidance](../knowledge/preferences/PREF-005-git-commits.md). Leave pushes, merges, history rewrites and worktree cleanup for explicit authorization. Verify clean status and retained work before removing any worktree.
