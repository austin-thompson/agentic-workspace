---
name: workspace-audit
description: Check this workspace for drift in Git boundaries, registry, skills or documentation.
---

From the workspace root run `bash scripts/health-check.sh`. Compare registry entries with local clones and inspect staged names, ignore coverage and relative links. Check skill names against folder names. Report failed commands, impact and minimal repairs without applying changes or printing sensitive values.
