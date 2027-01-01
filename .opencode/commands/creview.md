---
description: Run an opt-in routine independent review subagent on the secondary reviewer pool
agent: routine-reviewer
subagent: true
---

Load the `code-review` skill using the `skill` tool (or read `.agents/skills/code-review/SKILL.md` directly if unavailable) and consult `workflows/parallel-review.md` to independently review the requested changes or current working tree diff without modifying files. Return at most 15 lines in `severity | file:line | failure mode | minimal fix` format:

$ARGUMENTS
