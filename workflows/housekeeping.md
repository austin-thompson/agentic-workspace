# Workspace housekeeping

Run at milestone close, after a release or when switching projects. Start with
the [execution workflow](execution.md) for an active task or merged PR.
Keep the audit read-only. A finding alone does not authorize deletion,
publication, a hosted retry or a settings change.

## Automatic closeout

The delivering agent owns these steps. Run them as part of each delivery without waiting for a separate cleanup request.

1. At the start and after delivery run `python scripts/ws.py --json housekeeping` (`python3` on Linux) from the workspace root. Keep the first result in session memory. Use `--remote` for authorized hosted work. Compare findings per repository and task, including new, resolved and outstanding items, and group them into **In-scope / routine cleanup** versus **Out-of-scope** (with a brief path forward for separate follow-up) so unrelated changes never sneak into the current PR. Report incomplete comparisons separately.
2. Create experiments in `scratch/<task-id>/` with a local README.md giving the purpose, owner, useful outputs and retention or removal trigger. Keep shared toolchains separate. Preserve existing files and ask before deleting anything.
3. For flagged tasks compare `ws task next ID`, the record and actual PR head, merge revision and checks. Verify tag targets and distinguish PR checks from main. Preserve independent review, acceptance and live-call gates. For Git cleanup use the [merged branch procedure](execution.md#prune-merged-branches). Missing tracking refs are advisory.
4. Refresh stale builds in the delivered project using the approved project recipe below. Recheck housekeeping after repairs. If a warning persists, investigate the actual build inputs and report the unresolved warning. Never touch timestamps to clear it.

5. When a delivery changes documented prerequisites, commands, first-run behavior or licensing, check the affected README instructions against the [README standard](../docs/principles.md#repository-readmes). Exercise the changed path where possible and record what was verified or blocked.

### Approved local refresh

Keep build and install recipes in each owning repository (`README.md` or project instructions) rather than hardcoding project commands here. For a trusted, clean checkout at the reviewed revision:

- Verify output paths are ordinary files inside the repository's ignored build directories (or the documented PATH install directory when refreshing an installed CLI).
- Run the owning repository's documented build/install refresh recipe, refreshing both local build outputs and any PATH-installed executable you actually launch.
- Run the repository's offline checks (`ws lint`, `ws types`, `ws test`) and documented smoke test. Skip live provider calls.
- Remove obsolete executables that no longer match an active target only with explicit authorization.

If the toolchain, dependency cache, revision or path cannot be verified, report the blocker. The inventory command never executes build commands.

## Inspect

Start with `ws housekeeping` for the workspace and every clone in the
[registry](../config/repos.yaml). Use `ws --json housekeeping` for automation.
Add `--remote` only when you want Git to contact the configured remotes.
See the [command contract](../docs/commands.md#housekeeping) for partial results.
Include a read-only [simplify](../.agents/skills/simplify/SKILL.md) pass across
the audited scope to surface dead code, duplication, leftovers and shortcuts
without editing files, and check [config/checks.json](../config/checks.json)
against each repository's CI workflow for lint/type command drift.

For a closer look, run these commands from the workspace root in Git Bash.
This example uses `osrs-market-suite`.

```bash
python scripts/ws.py doctor
python scripts/health_check.py
for root in . repo/osrs-market-suite; do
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
  Record the actual retry result in the task. Follow [release conventions](../knowledge/preferences/PREF-003-release-tags.md).
- **Builds** — Check the executable people actually launch. Use
  `git ls-files -- '*.exe'` and `git check-ignore -v -- <build-output>`
  in repositories with compiled outputs. Keep generated binaries out of source commits. Publish
  distributables as release assets with checksums. An ignored debug build
  can lag behind a verified release. Prefer a fresh locked build or the
  verified release. Update launch instructions before retiring stale copies.
- **Scratch** — Inventory staging files, old PR drafts, temporary installers
  and known trial folders. Check exact paths, links, contents, ownership and
  retained copies. Keep active toolchains, user data and unpublished evidence.
  Remove only approved targets. Avoid blanket cleanup of ignored files or Temp.
- **Tasks** — Compare active statuses with shipped work across root `tasks/` and
  each registered repository's optional `tasks/` directory. Consolidate evidence,
  send unresolved checks to the next owner and search for inbound links with
  `git grep -n 'TASK-ID-handoff'`. Keep one current handoff per workstream.
  Delete closed tasks from `tasks/` (Git history is the archive) after
  preserving any durable notes in the owning repository.

## Verify

Repeat the health checks, inspect `git diff --check` and confirm relative links.
For publication, verify the intended PR file list and exact head, then the
post-merge run. Report outstanding local work, skipped checks and remaining
risks separately from repository health.

## Audit finding repairs

End every read-only workspace or repository audit with a dedicated **Finding repairs** section so every actionable repair is visually scannable at a glance. List each repair in priority order (High, Medium, Low) as a compact Markdown table with columns `Priority | Finding | Target | Minimal repair`, keeping cells short and adding an empty spacer row (`| | | |`) between data rows so wrapped lines stay clearly separated. When there are no findings, state `None.` under that heading.
