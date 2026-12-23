# Reassess inherited architecture when the product changes

2026-12-22 · [Knowledge index](../index.md) · [Market review](../../research/2026-12-22-osrs.md) · [Subsequent decision](../decisions/2026-12-22-osrs-suite.md)

**Symptom.** A quick price lookup appeared to require a database service, legacy data repairs and a separate hardening phase before a user could try it.

**Cause.** The reuse assessment started with existing components. The review exposed genuine problems in them, but their relevance depended on keeping the old runtime.

**Repeatable check.** Describe the smallest useful workflow from a clean checkout. Compare adapting the existing stack with a fresh implementation against the same criteria, including setup, correctness, data continuity and ongoing maintenance. Ask which findings still matter if the old system never runs.

In Market, accurate trade times and duplicate-free history remained essential. Repairing the old collector fell out of scope. Preserving old data remained important even with a fresh store.

At handoff, identify the active decision, mark the superseded plan and distinguish prototype evidence from runtime checks. See the [Market handoff](../../tasks/OSRS-006-handoff.md).
