# Release tags and notes

Confirmed 2026-12-22 · Updated 2027-01-01 · [Knowledge index](../index.md) · [Collaboration preferences](PREF-001-collaboration.md)

Applies across owned repositories (`agentic-workspace`, `osrs-market-suite`, and future projects).

- Use **annotated tags**. Save the Markdown notes to `release-notes.md` and run `git tag -a --cleanup=verbatim -F release-notes.md vX.Y.Z` to preserve the headings.
- Match the tag version to the repository's version source when one exists (for example, `VERSION` in `scripts/ws.py`).
- Set the **GitHub Release title** to match the Git tag exactly, including the leading `v` and any prerelease suffix (for example `v0.7.1`, `v0.4.0-alpha`, `v1.0.0-rc.1`). Omit repository names, Markdown formatting and descriptive text.
- Write tag messages like concise release notes so they work both in `git tag -l -n99` / `git show` and verbatim as GitHub Release notes (`gh release create vX.Y.Z --verify-tag --title vX.Y.Z --notes-from-tag`).
- Skip a separate `CHANGELOG.md` until a repository needs richer release history than tag notes and GitHub Releases provide.

## Version bump defaults (SemVer)

Follow an explicit bump requested by the owner; otherwise recommend the default below before tagging.

- **Post-1.0 (`vX.Y.Z`, `X >= 1`):**
  - **Major (`X`):** breaking CLI, JSON schema, config or workflow changes.
  - **Minor (`Y`):** backward-compatible new features, commands or capabilities.
  - **Patch (`Z`):** bug fixes, dependency bumps, docs or internal refactors with no new user-facing surface.
- **Pre-1.0 (`v0.Y.Z`, standard SemVer):**
  - **Minor (`0.Y.0`):** new user-facing features or subcommands, milestone deliveries, or breaking pre-1.0 changes (reserve `1.0.0` for an explicit stability declaration).
  - **Patch (`0.Y.Z`):** bug fixes, small polish, dependency updates and doc changes.
  - **Pre-release (`-alpha.N` / `-rc.N`):** early snapshots before a milestone stabilizes (for example `v0.1.0-alpha.1`).

## Release notes template

```markdown
## repository-name vX.Y.Z
One sentence describing what the release delivers.

## Highlights
- Group related user-facing or operational changes and cite their PRs or commit refs.

## Requirements & notes
- List applicable runtime requirements, breaking changes, and known caveats.
- Record which checks passed. Identify local checks, PR CI with its PR or revision, and tag-push CI with its tag as applicable.
```
