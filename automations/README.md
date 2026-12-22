# Local automation

Run `bash scripts/health-check.sh` from the workspace root for an on-demand audit. Exit zero means the checks passed. Investigate the first failure before retrying.

For each new job document its trigger, inputs, permissions, dry run, expected output and stop condition. Keep reusable commands in scripts and logs in scratch. Review side effects before enabling any schedule.
