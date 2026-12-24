# Onboard a standalone project

1. Check the [registry](../config/repos.yaml) and confirm the target under `repo/` is absent. For an existing clone inspect status, refs, remotes privately, worktrees, absolute paths, hooks and object alternates. Resolve dependencies before relocation.
2. Verify the parent ignores the target with `git check-ignore repo/NAME/README.md`. For an approved move, record a file manifest including hidden files, rename on the same volume and compare the manifest, refs and status. Never merge directories.
3. Confirm the project root with `git -C repo/NAME rev-parse --show-toplevel`. Read project instructions, build docs and CI. Identify the smallest safe baseline test and record its result.
4. Copy a registry entry using the remote alias and default branch from `git -C repo/NAME symbolic-ref --short refs/remotes/origin/HEAD` for origin. Verify other aliases similarly. Run [health checks](../scripts/health-check.sh).
5. For projects using Actions, follow the [maintenance standard](../docs/principles.md#github-actions-maintenance). Include a `tags:` trigger (default `tags: ['*']`) under `on.push` in the primary CI workflow, run `ws doctor`, verify the pinned runtimes and review the next hosted run for deprecation warnings.
6. Enable automatic head branch deletion on merge for owned GitHub repositories (`gh repo edit OWNER/REPO --delete-branch-on-merge`) and confirm with `gh repo view OWNER/REPO --json deleteBranchOnMerge`. Local branch pruning still follows [task execution](execution.md#prune-merged-branches).

## Find the first change

From the workspace root, run `git grep -n -E 'TASK_ID|P12345-987' -- scripts tests`.
Follow [task_state.py](../scripts/task_state.py) to the CLI and checkpoint consumers,
then open [task_contract](../tests/integration/interoperability.py). Run
`bash scripts/verify.sh full` to exercise that contract in a disposable clone.

Group modules by domain and name files for their responsibility. Follow local
test conventions such as test_pricing.py and pricing_test.go. Use stable IDs
for task records and `ws tasks` for titles. For workspace skills, use lowercase
letters, digits and single hyphens. Match the directory and front matter name.
Run `ws doctor` for the inventory and follow the [invocation policy](../knowledge/decisions/2026-12-24-skill-invocation.md).
