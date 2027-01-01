---
description: Run a read-only retrospective autopsy in the current session
---

Load the `autopsy` skill using the `skill` tool (or read `.agents/skills/autopsy/SKILL.md` directly if unavailable) and follow it in the current session using the conversation history, tool output, decisions, and Git state. Keep the audit strictly read-only and do not launch extra subagents or modify files:

$ARGUMENTS
