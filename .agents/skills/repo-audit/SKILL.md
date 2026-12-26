---
name: repo-audit
description: Run a read-only health, CI, docs/tasks drift and simplify audit on a single registered child repository.
---

Identify the target registered repository from `config/repos.yaml` (from the user's request or caller context; ask if ambiguous) and read its project instructions before auditing.

From the workspace root, run `python scripts/ws.py check --project <id>` (`python3` on Linux) to execute its native lint, type and test checks without modifying files. Inspect Git status, staged names, branch/upstream hygiene, `.gitignore` coverage, tracked binaries and stale local builds (`target/`, `bin/`). Verify `.github/workflows/` and Dependabot hygiene against `config/checks.json`, check relative Markdown links, and compare `README.md`, `ROADMAP.md` and `<repo>/tasks/` against recent merged work for drift or closed tasks that should be removed. Include a read-only [simplify](../simplify/SKILL.md) pass over the repository's codebase for dead code, duplication, leftovers and shortcuts. Report failed commands, impact and minimal repairs without applying changes or printing sensitive values.

End every audit with a dedicated **Finding repairs** section so every actionable repair is visually scannable at a glance. List each repair in priority order (High, Medium, Low) as a compact Markdown table with columns `Priority | Finding | Target | Minimal repair`, keeping cells short and adding an empty spacer row (`| | | |`) between data rows so wrapped lines stay clearly separated. When there are no findings, state `None.` under that heading.
