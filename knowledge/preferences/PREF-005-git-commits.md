# Git commit guidance

Confirmed 2026-12-31 · [Knowledge index](../index.md) · [Collaboration preferences](PREF-001-collaboration.md) · [Pull request format](PREF-004-pull-requests.md)

Applies across owned repositories (`agentic-workspace`, `osrs-market-suite`, and future projects), while preserving stricter project-specific requirements when present.

## Policy defaults

| Action | Default |
| --- | --- |
| Create feature branch (off `origin/<default>`) | Automatic |
| Local commit at a verified milestone | Automatic |
| Push upstream | Explicit approval |
| Open or update a PR | Explicit approval |
| Merge a PR | Explicit approval |
| Merge strategy | Squash merge |
| Rewrite history (`amend`, `rebase`, `squash`, `reset`) | Explicit approval |

Enforce through agent guidance only. Skip commit hooks, commitlint and CI commit-message checks unless a demonstrated consistency problem justifies them.

## Commit message format

Use lightweight Conventional Commits:

```text
<type>(<optional scope>): <imperative description>

<optional explanation of why>
```

| Type | Purpose |
| --- | --- |
| `feat` | New functionality |
| `fix` | Bug fix |
| `refactor` | Restructuring without behavior changes |
| `perf` | Performance improvement |
| `docs` | Documentation |
| `test` | Test changes |
| `build` | Dependencies and build tooling |
| `ci` | CI/CD changes |
| `chore` | General maintenance |
| `revert` | Reverting a previous change |

- Use a lowercase, imperative subject under 72 characters with no trailing period.
- Include a scope only when it adds clarity.
- Explain motivation or trade-offs in the body when the diff alone is not self-explanatory.
- Mark breaking changes with `!` after the type/scope and a `BREAKING CHANGE:` footer.

**Examples:**

```text
feat(tasks): discover tasks in registered repositories
fix(bootstrap): preserve existing local configuration
refactor: consolidate Git subprocess helpers
docs: standardize Git commit guidance
```

## Verified milestones and branch commits

Commit automatically at each independently verified logical milestone, including multiple milestones within a larger task. Keep feature-branch commits concise—they act as recovery points and document incremental progress.

- **One logical change per commit:** Keep each commit focused and independently reversible.
- **Keep related edits together:** Include accompanying tests and docs in the same commit when they belong to the change; separate unrelated cleanup or maintenance.
- **Commit working states:** Run relevant checks and tests before committing and confirm no unresolved blockers affect the change.
- **Inspect before committing:** Stage explicit paths (avoid bulk staging), review staged paths and the complete staged diff, and verify only intended changes are included.

## Squash merge commits

Default to squash merging when an authorized PR merges. Preserve individual commits only when their separate history has lasting standalone value.

Curate the squash commit message from three sources:

1. **Branch commit history** — capture meaningful incremental changes.
2. **Final diff** — verify what actually survived implementation.
3. **PR description** — preserve motivation, key decisions and verification.

Consolidate overlapping changes, drop intermediate mistakes or superseded approaches, and scale detail to complexity (a typo fix still gets a one-line commit). For non-trivial changes, include a short verification summary of meaningful checks actually performed.

**Example non-trivial squash commit:**

```text
feat(tasks): support task discovery across registered repositories

Allow projects to maintain their own task backlogs while preserving
a centralized workspace view of active work.

Changes:
- Discover tasks in registered project directories.
- Consolidate task discovery into a shared implementation.
- Handle projects without task directories gracefully.
- Update workspace commands and documentation.

Rationale:
- Keep product-specific work alongside its owning repository.
- Reduce duplication in the workspace task backlog.

Verification:
- Added regression coverage for cross-repository discovery.
- Verified compatibility with existing workspace tasks.
```

## References

A commit should remain understandable after its originating task file is deleted.

- **Omit by default:** Ephemeral workspace task IDs (keep them in working notes, handoffs and local checkpoints).
- **Include when useful:** Durable references such as PR numbers, GitHub issues, ADRs, permanent specs and release versions.
