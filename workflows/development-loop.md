# Bounded development loop

Use one approved phase and one task at a time. The orchestrator owns progress and checkpoints. The implementer owns assigned files. The independent reviewer reads the diff and evidence. Follow [verification](../docs/verification.md) and [parallel review](parallel-review.md).

1. Read [current](../planning/current.md) and [backlog](../planning/backlog.md). Pick the first eligible task. Record owner, scope, acceptance check and stop condition in a [task](../templates/task.md). Inspect Git status and run preflight. Capture known failures before editing.
2. Start or inspect the task checkpoint. Add a failing scenario, implement the smallest change, run targeted and acceptance checks. Record evidence. Recheck all affected repositories.
3. Run [simplify](../.agents/skills/simplify/SKILL.md) across the complete body of work and rerun checks, then record verify only after passing. Obtain independent review. For any failure or actionable finding record fail and repeat verification after repair. Stop after three failures, on missing authorization, unexpected edits, scope change or exhausted budget. Record block if needed.
4. Record review after clearance. Update durable progress and link evidence. Local commits at verified milestones follow [Git commit guidance](../knowledge/preferences/PREF-005-git-commits.md). Continue only within approved scope. Stop at the phase checkpoint for human acceptance. No automatic pushes, merges, history rewrites or scheduling.

## Local checkpoint commands

Run with python on Windows or python3 on Linux. Replace the example ID and evidence with real values.

```bash
python scripts/checkpoint.py P2-001 status
python scripts/checkpoint.py P2-001 start "Baseline checked"
python scripts/checkpoint.py P2-001 verify "Acceptance run reference"
python scripts/checkpoint.py P2-001 review "Independent review reference"
```

Use fail for a failed attempt, block for an external dependency and resume only after the blocker is resolved and any required approval is recorded. The failure count persists across resume. One writer per task. Evidence is operator supplied. The helper records transitions and cannot grant authority or certify test results.

After interruption inspect status, compare the actual diff and last evidence, and continue at the first incomplete step. Ignore orphan temporary files. If state is missing, reconstruct from durable records and repeat uncertain checks. Never repeat external effects blindly.
