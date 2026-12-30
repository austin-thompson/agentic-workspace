---
name: workspace-audit
description: Check this workspace for drift in Git boundaries, registry, skills or documentation.
---

From the workspace root run `python scripts/health_check.py` (`python3` on Linux). Compare registry entries with local clones and inspect staged names, ignore coverage, relative links and task locations (root `tasks/` vs. registered `<repo>/tasks/`). Check skill names against folder names and verify `config/checks.json` matches each repository's CI lint/type commands. Include a read-only [simplify](../simplify/SKILL.md) check for dead code, duplication, leftovers and shortcuts. If a command fails with an environment-shaped error, such as a process start-up code like `0xc0000142` or `Permission denied` on paths it owns, rerun only that command outside the sandbox before reporting it, and classify it as environmental if it passes ([LES-002](../../../knowledge/lessons/LES-002-sandbox-environment-failures.md)). Report failed commands, impact and minimal repairs without applying changes or printing sensitive values.

End every audit with a dedicated **Finding repairs** section so every actionable repair is visually scannable at a glance. List each repair in priority order (High, Medium, Low) as a compact Markdown table with columns `Priority | Finding | Target | Minimal repair`, keeping cells short and adding an empty spacer row (`| | | |`) between data rows so wrapped lines stay clearly separated. When there are no findings, state `None.` under that heading.
