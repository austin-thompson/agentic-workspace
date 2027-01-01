# Onboard a standalone project

1. Check the [registry](../config/repos.yaml) and confirm the target under `repo/` is absent. For an existing clone inspect status, refs, remotes privately, worktrees, absolute paths, hooks and object alternates. Resolve dependencies before relocation.
2. Verify the parent ignores the target with `git check-ignore repo/NAME/README.md`. For an approved move, record a file manifest including hidden files, rename on the same volume and compare the manifest, refs and status. Never merge directories.
3. Confirm the project root with `git -C repo/NAME rev-parse --show-toplevel`. Read project instructions, build docs and CI. Identify the smallest safe baseline test and record its result.
4. Copy a registry entry using the remote alias and default branch from `git -C repo/NAME symbolic-ref --short refs/remotes/origin/HEAD` for origin. Verify other aliases similarly. Run [health checks](../scripts/health_check.py).
5. For projects using Actions, follow the [maintenance standard](../docs/principles.md#github-actions-maintenance). Copy `.github/dependabot.yml` (preserving other ecosystems, with weekly schedule, 7-day `cooldown` and `minor`/`patch` groups) and `.github/workflows/dependabot-auto-merge.yml`, and add the repository's primary package ecosystem (`gomod`, `cargo`, `pip`, etc.) with the same weekly schedule, 7-day `cooldown` and `minor`/`patch` group when the project has pinned dependencies. Include a `tags:` trigger (default `tags: ['*']`) under `on.push` in the primary CI workflow, run `ws doctor`, verify the pinned runtimes and review the next hosted run for deprecation warnings.
6. Configure hosted GitHub repository settings for owned repositories:
   - Enable head branch deletion, auto-merge and squash-default merges (disable merge commits): `gh repo edit OWNER/REPO --delete-branch-on-merge --enable-auto-merge --enable-merge-commit=false` and confirm with `gh api repos/OWNER/REPO --jq '{allow_auto_merge, allow_merge_commit, delete_branch_on_merge}'`.
   - Apply the `Protect main` ruleset from [protect-main-ruleset.json](../templates/github/protect-main-ruleset.json) after substituting `<REQUIRED_JOB_NAME>` with every required CI job (both static/lint/guard and integration/test checks) (`gh api -X POST repos/OWNER/REPO/rulesets --input ...`), and confirm with `gh api repos/OWNER/REPO/rulesets --jq '.[] | {id, name, enforcement}'`. Free private repositories do not support GitHub rulesets; rely on repository-local pre-commit hooks and `ws guard` there.
   - For public repositories using Dependabot auto-merge, apply the scoped `pull_request_target` policy from [allow-dependabot-auto-merge-policy.json](../templates/github/allow-dependabot-auto-merge-policy.json): `gh api -X POST repos/OWNER/REPO/actions/policies --input templates/github/allow-dependabot-auto-merge-policy.json` and confirm with `gh api repos/OWNER/REPO/actions/policies --jq '.policies[] | {id, name, enforcement}'`.
   - Local branch pruning still follows [task execution](execution.md#prune-merged-branches).

7. Wire registered projects into [config/checks.json](../config/checks.json) with non-empty `lint`, `types` and `test` commands matching the repository's CI workflow, and verify `ws check --project NAME` passes locally and records a fresh verification receipt. Keep private unregistered repositories out of `config/checks.json`.
8. Optionally add a standalone-safe repository-local `.githooks/pre-commit` (executable `100755`, with `.githooks/* text eol=lf` in `.gitattributes`) that delegates to `ws guard --staged` when `ws` is on `PATH` and falls back cleanly to standalone default-branch and `git diff --cached --check` guards (plus secret/unit checks for private repos), activated locally via `git config --local core.hooksPath .githooks` (or `python scripts/bootstrap.py --install-hooks` at the workspace root).
9. Review the root README against the [README standard](../docs/principles.md#repository-readmes) and check fresh-clone link hygiene (ensure relative Markdown links do not point to empty un-tracked directories—track a `.gitkeep` or `README.md` when linking to an empty folder). Follow the first-run instructions from the standalone clone, confirm the expected result and locate the canonical verification command. Record prerequisites or environment limits that prevented verification.
10. Add an optional `tasks/` directory (with a short `tasks/README.md` when no tasks are active) if the project tracks active work in Markdown alongside code so `ws tasks`, `ws morning` and `ws handoff` discover repo tasks automatically via `config/repos.yaml`. Omit `Repository:` or set `Repository: .` in repo task files so they stay standalone-friendly, and delete closed task files once merged.

## Private repositories

Private repositories (such as personal dotfiles or configuration backups) may live under `repo/` as standalone, Git-ignored clones without registering them in [config/repos.yaml](../config/repos.yaml). Keeping them unregistered avoids disclosing private repository names in a public workspace and keeps fresh-machine `bootstrap.py --clone` and `health_check.py` independently usable. Unregistered clones keep their own Git history and stricter project rules (for example opt-in commits/pushes and secret exclusions) and are excluded from `ws` discovery; no separate `repos.local.yaml` is maintained unless recurring private-repo automation justifies it.

## Find the first change

From the workspace root, run `git grep -n -E 'TASK_ID|P12345-987' -- scripts tests`.
Follow [task_state.py](../scripts/task_state.py) to the CLI and checkpoint consumers,
then open [task_contract](../tests/integration/interoperability.py). Run
`python -B tests/integration/verify.py full` to exercise that contract in a disposable clone.

Group modules by domain and name files for their responsibility. Follow local
test conventions such as test_pricing.py and pricing_test.go. Use stable IDs
for task records and `ws tasks` for titles. For workspace skills, use lowercase
letters, digits and single hyphens. Match the directory and front matter name.
Run `ws doctor` for the inventory and follow the [invocation policy](../knowledge/decisions/DEC-003-skill-invocation.md).

## Standalone checks

Prefer the project's existing verification commands. For an approved new
project with no root verify.sh, run the [starter](../scripts/project_bootstrap.py)
from this workspace. Substitute the confirmed standalone Git root and choose
python, go or rust. Use python3 on Linux.

```bash
python -B scripts/project_bootstrap.py repo/NAME python
(cd repo/NAME && bash verify.sh)
```

Review the file before running it. The starter installs nothing, does not
register the project and never overwrites local content. A differing file
stops creation. The Python profile discovers standard library unit tests
and rejects empty discovery. Go uses vet, build and tests. Rust requires
a lockfile, rustfmt and Clippy. Supply dependencies separately.

Record the command in the project README and run it from a disposable copy
without the workspace. Verify a failing control and recovery. Add an
appropriate input contract, dependency check and regression record as the
project grows. Keep tool configuration and CI in the project. When enabling
`ws lint`, `ws types` or `ws test` for the project, verify its entry in
[config/checks.json](../config/checks.json) matches the repository's native CI
lint, type and test commands. Adding a registry entry alone does not enable
workspace execution.
