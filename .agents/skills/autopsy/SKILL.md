---
name: autopsy
description: Run a read-only retrospective autopsy on a completed task, delivery, audit or incident to identify root causes, friction points and minimal preventive fixes.
---

Use when the owner asks for an autopsy or retrospective on recent work, a missed rule, a delivery cycle or an incident. Keep the audit read-only—never edit files or run external changes unless explicitly authorized afterwards.

Cite primary evidence (exact files, rules, commands, commits or tool outputs) and distinguish confirmed causes from hypotheses. Favor small structural fixes (automated checks, concrete CLI defaults, tighter entry-point links) over documentation bloat.

Present the report with a short **TL;DR** followed by these four sections:

1. **Primary miss or failure** — State what happened, where the governing rule or guard lives, why it was bypassed and the minimal repair to prevent recurrence.
2. **Other friction points** — List each item as a scannable bold bullet (avoid wide tables) with separate sub-bullets for **Cause** and **Resolution / prevention**.
3. **What worked well** — Highlight concrete patterns worth repeating.
4. **Suggested follow-ups** — Prioritize High, Medium or Low. Omit invented items if nothing else warrants action.
