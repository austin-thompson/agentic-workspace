# Local automation

Run `python scripts/health_check.py` (`python3` on Linux) from the workspace root for an on-demand audit. Exit zero means the checks passed. Investigate the first failure before retrying.

For each new job document its trigger, inputs, permissions, dry run, expected output and stop condition. Keep reusable commands in scripts and logs in scratch. Review side effects before enabling any schedule.

## Hosted audit

The [audit workflow](../.github/workflows/audit.yml) tests its own changes on pull requests and main. Run it manually on reviewed main for a one-off check. Its Monday 09:17 UTC job is skipped unless the repository Actions variable `WS_WEEKLY_AUDIT` equals `enabled`. Leave this unset until recurring runner use is approved. Remove the value to stop future runs. Cancel an active run separately.

Dry run locally with `python -B tests/integration/verify.py targeted`. The job reads committed workspace files, uses synthetic fixtures, requests contents read and stops after five minutes. It has no deployment, write token, private inputs or automatic retry. Inspect the attempt, SHA and outcome in the Actions summary and use the logs for failures or timeouts. Investigate before rerunning. Hosted evidence follows repository log retention. No local scheduler is installed.

The [lookup workflow](../.github/workflows/task-lookup.yml) also tests changes to itself with a fixed public task title on the candidate revision. Manual dispatch uses the [approved inputs](../docs/operations.md) and checks the revision before checkout.
