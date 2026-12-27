---
name: recall
description: Summarize recent conversations, decisions, open threads and active work across a configurable lookback window (default 2 days, accepts hours or days).
---

Read-only lookback across recent conversations and workspace activity to restore shared context without dumping raw logs.

## Window

- Default to the last **2 days** (`48h`) when no window is specified.
- Accept an explicit window in hours or days (for example `6h`, `12h`, `2d`, `5d`, or natural phrasing like "last 8 hours" or "past 3 days").
- Compute the cutoff timestamp from the current time and skip conversations whose last update predates it.

## Gather context (read-only)

1. **Recent conversations:**
   - In Antigravity, list recent conversations within the window (via `ConversationService/ListConversations` or local `<appDataDir>/brain/<id>/.system_generated/logs/transcript.jsonl` mtimes) and read only compact `transcript.jsonl` entries (user requests, decisions, PRs/commits, and final summaries). Never load full tool outputs or `transcript_full.jsonl` unless a single truncated entry is essential.
   - In Codex or other clients without Antigravity transcripts, inspect recent session logs (for example `$CODEX_HOME/sessions`) and recent `git log` across registered repositories within the window.
2. **Workspace state:** Run `python scripts/ws.py --json context` (`python3` on Linux) when helpful to cross-check active tasks, open handoffs and current branches against chat history.
3. **Privacy & boundaries:** Redact credentials, tokens and private personal paths. Prior chat approvals provide context only—they do not silently grant external authorization for new destructive or hosted actions unless confirmed in the current request.

## Report format

Keep the summary concise and scannable under four headings:

1. **Window & sources** — Exact lookback window and count of conversations/sources reviewed.
2. **Decisions & preferences** — Key design choices, workflow rules and scope boundaries agreed during the window.
3. **Shipped & in-flight work** — Merged PRs, commits, active branches and open tasks with links.
4. **Open items** — Unresolved questions, blockers or pending follow-ups (or `None.`).
