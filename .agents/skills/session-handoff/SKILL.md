---
name: session-handoff
description: Capture progress for resuming an interrupted task or transferring it to another agent.
---

Inspect status and HEAD in each affected repository. Separate pre-existing edits from session changes. Use the [handoff template](../../../templates/handoff.md) in `tasks/` or respond inline when requested. Preserve exact checks and pending approvals, redact secrets and identify the next executable step.

Use [portable handoffs](../../../docs/commands.md#portable-handoffs). On receipt, run `ws --json context` and `ws --json handoff ID`. Compare both Git roots, revisions and diffs with the records. Reproduce a relevant check. Resolve missing edits, discrepancies and authorization gates before continuing. A missing local checkpoint cannot prove that work is new.
