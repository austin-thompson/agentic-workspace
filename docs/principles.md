# Principles

1. Keep core operations offline and reproducible in Git Bash and Linux. Document new dependencies and the need for them.
2. Preserve repository boundaries, history, local edits and secret ownership. Use disposable fixtures for mutations.
3. Express durable procedures in Markdown. Keep agent-specific adapters small.
4. Test observable outcomes, including failure and recovery. Give each new capability a repeatable scenario.
5. Keep autonomy bounded by approved scope. Stop at acceptance checkpoints and respect [workspace instructions](../AGENTS.md).
6. Obtain explicit approval before changing governance, weakening tests or relaxing the [contract](workspace-contract.md).
7. Keep work portable across clients. An agent with repository and shell access should discover the rules, recover verified progress, perform authorized work and leave a usable handoff without the previous conversation. Keep authentication and execution permissions with each client.

## GitHub Actions maintenance

Pin external GitHub actions and reusable workflows to full commit SHAs with release comments such as `# v1.2.3`. Verify the tag and inspect the pinned action's `runs.using` against current runner guidance. Resolve deprecation warnings before enforcement.

Copy the [Dependabot configuration](../.github/dependabot.yml) into repositories with workflows, preserving other ecosystem entries. Check weekly, group minor and patch releases, review majors separately and merge manually after CI passes.

Trigger primary push-based CI workflows on pushed tags (default `tags: ['*']` under `on.push`) so release and experimental tags are verified on the exact tagged commit without altering `main` branch protection rules. Prefer `tags: ['*']` over `tags: ['v*']` because wildcard matching catches ad-hoc and experimental tags automatically; scope to a prefix such as `v*` only when a repository pushes frequent non-CI tags or has tight runner budgets.
