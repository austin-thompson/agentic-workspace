---
description: Run an opt-in high-risk adversarial review subagent on the specialist pool
agent: claude-specialist
subagent: true
---

Follow the [code-review skill](../../.agents/skills/code-review/SKILL.md) and [parallel review workflow](../../workflows/parallel-review.md) for a high-risk, read-only adversarial review of the requested changes or current working tree diff. Challenge planning assumptions, edge cases, security/permission boundaries, and missing regression tests. Return at most 15 lines in `severity | file:line | failure mode | minimal fix` format:

$ARGUMENTS
