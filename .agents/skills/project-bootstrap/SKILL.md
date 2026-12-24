---
name: project-bootstrap
description: Onboard a standalone Git project into this workspace or verify its initial setup.
---

Follow [onboarding](../../../workflows/onboarding.md). Distinguish an existing clone from an absent project before any filesystem changes. Stop on destination collisions or unresolved worktree dependencies. Return the verified root, branch, baseline command and registry changes.

Check for existing native verification first. For a new project follow
[standalone checks](../../../workflows/onboarding.md#standalone-checks).
Confirm a second run preserves edits and report the failing control and recovery.
Keep hosted changes and installations subject to explicit approval.
