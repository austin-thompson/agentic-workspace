---
name: diagnose
description: Run an independent read-only root-cause diagnosis on a persistent bug, failing test or stuck debugging loop.
---

Use when a bug, failing test or investigation stalls—especially after two failed fix attempts. Keep the diagnosis strictly read-only so the primary builder retains implementation ownership.

Gather or confirm expected behavior, actual behavior, relevant files, and failed approaches with observed evidence. Trace the failure from primary sources (code, logs, diffs, specs) rather than guessing.

Return a concise, structured report:

1. **Root cause** — State the confirmed cause (or ranked hypotheses with distinguishing evidence if unconfirmed).
2. **Evidence** — Cite exact `file:line` references, inputs and observations.
3. **Minimal fix** — Propose the smallest safe change and call out edge cases or blast radius.
4. **Verification** — Specify the exact command or regression test that proves the fix.
