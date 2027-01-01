---
name: critique
description: Challenge a proposed design, architecture or implementation plan before investing in code.
---

Use to pressure-test a consequential design, architecture or implementation plan before writing code. Keep the critique strictly read-only.

Inspect the proposed plan against repository constraints, existing patterns and primary evidence (exact files, contracts and prior decisions). Distinguish confirmed constraints from assumptions.

Return a concise, structured critique:

1. **Verdict** — State whether to proceed as-is, adjust before building or rethink, with the top reason.
2. **Key risks and blind spots** — Rank material failure modes, hidden assumptions, boundary regressions or unnecessary abstractions by impact.
3. **Simpler alternatives** — Propose lower-complexity options where justified.
4. **Decisions to settle** — List only concrete questions or trade-offs that must be resolved before implementation.
