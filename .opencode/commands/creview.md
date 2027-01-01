---
description: Run an opt-in routine independent review subagent on the secondary reviewer pool
agent: claude-reviewer
subagent: true
---

Follow the [code-review skill](../../.agents/skills/code-review/SKILL.md) and [parallel review workflow](../../workflows/parallel-review.md) to independently review the requested changes or current working tree diff without modifying files. Return at most 15 lines in `severity | file:line | failure mode | minimal fix` format:

$ARGUMENTS
