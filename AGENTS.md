# Personal workspace

Use this repository to coordinate engineering, research, tasks, automation and shared knowledge. At session start, read and apply the [collaboration preferences](knowledge/preferences/2026-12-22-collaboration.md), including communication guidance. Follow the [workspace guide](README.md) and check project instructions before editing a registered clone.

- Proceed independently on routine, reversible local work. Obtain explicit authorization for destructive operations, external changes or disclosures, installations and global configuration. Keep commits and pushes opt-in.
- Check the Git root, branch, status and applicable instructions before editing. Use explicit paths. Preserve local work and avoid bulk staging. Each [registered project](config/repos.yaml) owns its code and Git history. Never add a nested repository or submodule here.
- Use [onboarding](workflows/onboarding.md) for new projects and [task execution](workflows/execution.md) for work in progress. Run relevant checks and report evidence, skipped checks and remaining risk.
- For each delivery, follow [automatic closeout](workflows/housekeeping.md#automatic-closeout). Compare findings before and after work, group experiments by task and refresh approved stale builds.
- When a PR closes, [prune eligible local branches](workflows/execution.md#prune-merged-branches) after verifying they are merged into the fetched default branch. This rule authorizes safe local pruning. Remote branch deletion requires separate authorization.
- Use [parallel review](workflows/parallel-review.md) when delegation is authorized. Assign one writer per worktree and one integration owner.
- Follow the [research workflow](workflows/research.md). Cite primary evidence, date changing claims and distinguish inference from observation. Keep Markdown concise and link relatively.
- Update the [knowledge index](knowledge/index.md) for durable, reusable findings. Consolidate duplicates and link superseded decisions. Keep personal details in ignored private storage and credentials in a secret manager. Redact outputs.
