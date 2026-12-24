# Workspace housekeeping

Run at milestone close, after a release or when switching projects. Start with
the [execution workflow](execution.md) for an active task or merged PR.
Keep the audit read-only. A finding alone does not authorize deletion,
publication, a hosted retry or a settings change.

## Inspect

Start with `ws housekeeping` for the workspace and every clone in the
[registry](../config/repos.yaml). Use `ws --json housekeeping` for automation.
Add `--remote` only when you want Git to contact the configured remotes.
See the [command contract](../docs/commands.md#housekeeping) for partial results.

For a closer look, run these commands from the workspace root in Git Bash.
This example uses Switchboard.

```bash
bash scripts/ws doctor
bash scripts/health-check.sh
for root in . repo/switchboard; do
  git -C "$root" status --short --branch
  git -C "$root" branch -vv
  git -C "$root" worktree list
  git -C "$root" stash list --format='%gd'
  git -C "$root" log --oneline '@{upstream}..HEAD'
  git -C "$root" diff --stat '@{upstream}' HEAD
done
```

If a branch has no upstream, inspect the configured remote and default branch
before comparing. Check staged, unstaged and untracked work separately.
An ahead count can include merge commits. Use the file diff to identify the
actual unpublished work. Preserve local commits and unrelated worktrees.

## Reconcile after review

- **Git** — With network access, compare `git ls-remote --heads origin` and
  `git remote prune --dry-run origin` inside each repository. Check refspecs
  and preserve any tip with unique work. Pruning stale tracking refs affects
  the local cache. Follow [merged branch rules](execution.md#prune-merged-branches)
  for local branches and separate authorization for remote deletion.
- **Releases** — Compare the annotated tag target, merged commit and hosted
  run SHAs. Inspect failed job annotations and executed steps before changing
  code. A runner allocation failure can justify retrying only the failed job.
  Record the actual retry result in the task. Follow [release conventions](../knowledge/preferences/2026-12-22-release-tags.md).
- **Builds** — Check the executable people actually launch. Use
  `git ls-files -- '*.exe'` and `git check-ignore -v -- target/debug/swb.exe`
  in Switchboard. Keep generated binaries out of source commits. Publish
  distributables as release assets with checksums. An ignored debug build
  can lag behind a verified release. Prefer a fresh locked build or the
  verified release. Update launch instructions before retiring stale copies.
- **Scratch** — Inventory staging files, old PR drafts, temporary installers
  and known trial folders. Check exact paths, links, contents, ownership and
  retained copies. Keep active toolchains, user data and unpublished evidence.
  Remove only approved targets. Avoid blanket cleanup of ignored files or Temp.
- **Tasks** — Compare active statuses with shipped work. Consolidate evidence,
  send unresolved checks to the next owner and search for inbound links with
  `git grep -n 'TASK-ID-handoff'`. Keep one current handoff per workstream.
  Retire obsolete records only after preserving their useful content.

## Verify

Repeat the health checks, inspect `git diff --check` and confirm relative links.
For publication, verify the intended PR file list and exact head, then the
post-merge run. Report outstanding local work, skipped checks and remaining
risks separately from repository health.
