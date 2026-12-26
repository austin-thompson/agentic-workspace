---
name: simplify
description: Review a complete body of work to simplify code, share reusable logic, remove dead code and leftovers, and fix shortcuts.
---

Review the complete body of work across the target branch diff, local edits and affected files (or the audited scope).

- Identify missed opportunities for simplicity and reduce unnecessary complexity while preserving behavior.
- Reuse code that makes sense to be shared instead of duplicating logic.
- Remove code, imports, helpers, flags, configuration or files that are now dead.
- Find and remove leftovers from previous attempts, such as unused scaffolds, stale comments, temporary fixtures or debug hooks.
- Find shortcuts taken during implementation and replace them with proper, durable solutions.

When closing a feature or PR, or when invoked directly to simplify local work, run deterministic lint/type checks (`ws lint`, `ws types`) first so mechanical formatting and import noise are already clear, then apply reversible in-scope simplifications directly, rerun relevant verification checks and report what was simplified, removed or deferred. When run as part of a read-only audit, report simplification findings with file, impact and minimal repairs without editing files.
