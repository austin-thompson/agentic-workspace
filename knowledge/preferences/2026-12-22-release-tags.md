# Release tags and notes

Confirmed 2026-12-22 · [Knowledge index](../index.md) · [Collaboration preferences](2026-12-22-collaboration.md)

Applies across owned repositories (`agentic-workspace`, `agentdash`, `osrs-market-suite`, and future projects).

- Use **annotated tags** (`git tag -a vX.Y.Z`) rather than lightweight tags or one-line messages.
- Match the tag version to the repository's version source when one exists (for example, `VERSION` in `scripts/ws.py`).
- Write tag messages like concise release notes so they work both in `git tag -l -n99` / `git show` and verbatim as GitHub Release notes (`gh release create vX.Y.Z --verify-tag --notes-from-tag`).
- Include:
  1. A one-line summary of the release.
  2. **Highlights:** grouped user-facing or operational changes with PR numbers or commit refs.
  3. **Requirements & notes:** runtime requirements, breaking changes, known caveats, and verification status.
- Skip a separate `CHANGELOG.md` until a repository needs richer release history than tag notes and GitHub Releases provide.
