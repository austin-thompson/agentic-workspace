---
description: Run an opt-in high-risk adversarial review subagent on the specialist pool
agent: specialist
subagent: true
---

Load the `code-review` skill using the `skill` tool (or read `.agents/skills/code-review/SKILL.md` directly if unavailable) and consult `workflows/parallel-review.md` for a high-risk, read-only adversarial review of the requested changes or current working tree diff. Challenge planning assumptions, edge cases, security/permission boundaries, and missing regression tests. Return at most 15 lines in `severity | file:line | failure mode | minimal fix` format:

$ARGUMENTS
