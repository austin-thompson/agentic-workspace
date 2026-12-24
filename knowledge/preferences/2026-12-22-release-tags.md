# Release tags and notes

Confirmed 2026-12-22 · [Knowledge index](../index.md) · [Collaboration preferences](2026-12-22-collaboration.md)

Applies across owned repositories (`agentic-workspace`, `agentdash`, `osrs-market-suite`, and future projects).

- Use **annotated tags**. Save the Markdown notes to `release-notes.md` and run `git tag -a --cleanup=verbatim -F release-notes.md vX.Y.Z` to preserve the headings.
- Match the tag version to the repository's version source when one exists (for example, `VERSION` in `scripts/ws.py`).
- Write tag messages like concise release notes so they work both in `git tag -l -n99` / `git show` and verbatim as GitHub Release notes (`gh release create vX.Y.Z --verify-tag --notes-from-tag`).
- Skip a separate `CHANGELOG.md` until a repository needs richer release history than tag notes and GitHub Releases provide.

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
