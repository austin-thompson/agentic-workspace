# Pull request format

Confirmed 2026-12-30 · Updated 2026-12-31 · [Knowledge index](../index.md) · [Collaboration preferences](PREF-001-collaboration.md) · [Git commit guidance](PREF-005-git-commits.md)

Applies across owned repositories (`agentic-workspace`, `osrs-market-suite`, and future projects).

- Keep PR titles concise and imperative (for example, `feat: add brief export` or `docs: standardize PR format`).
- Scale body detail to the risk:
  - **Trivial PRs** (1–3 low-risk files such as doc, typo or isolated test changes): use a short summary and verification list—no extra ceremony.
  - **Non-trivial PRs** (>3 files, or touching CI/workflows, governance, config, schemas, or core contracts): use the **1-screen PR Brief** template below. In this workspace, `ws brief` ([commands](../../docs/commands.md)) can optionally scaffold the risk-ranked file table.
- Order changed files by risk (`high` → `medium` → `low`) rather than alphabetically on non-trivial PRs so reviewers inspect the highest-impact paths first.
- Record actual verification checks and results. Omit `Remaining risk` only when there are no skipped checks, follow-ups or caveats worth surfacing; never invent checks or risks to fill a section.
- Skip per-repo `.github/pull_request_template.md` files until a repository accepts external contributors or relies heavily on manual GitHub web-UI PR creation.
- Default to squash merging with a curated commit message summarizing branch commits, final changes, rationale and verification per [Git commit guidance](PREF-005-git-commits.md); preserve individual commits only when their separate history has lasting standalone value.

## Trivial PR template

```markdown
## Summary
- One or two bullets on what changed and why.

## Verification
- `<command or check>` — passed
```

## Non-trivial PR template (1-screen PR Brief)

```markdown
## PR Brief — <short title>

### What changed & why
- Up to 4 bullets covering the outcome and key design trade-offs.

### Review order by risk

| Risk | File |
| --- | --- |
| **high** | `path/to/highest-impact-file` |
| | |
| **medium** | `path/to/supporting-file` |
| | |
| **low** | `path/to/test-or-doc-file` |

### Verification

| Check | Status |
| --- | --- |
| `<command or check>` | passed |

### Remaining risk
- Caveats, skipped checks, or follow-up items (omit section if none).
```
