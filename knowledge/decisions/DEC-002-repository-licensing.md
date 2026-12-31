# Repository licensing convention

2026-12-22 · Accepted · [Knowledge index](../index.md)

## Context and constraints

`agentic-workspace`, `agentdash` and `osrs-market-suite` are public repositories maintained by a sole author while building in public. Without a root `LICENSE`, default copyright restricts reuse even on public repositories. `osrs-market-suite` already uses Apache License 2.0, while `agentic-workspace` and `agentdash` had no license file.

## Options and trade-offs

- **Leave unlicensed:** Keeps default copyright, which works for private-only or read-only repos but blocks legitimate reuse and creates friction for public tools and templates.
- **Unify on Apache-2.0:** Adds an explicit patent grant and modification notices everywhere, at the cost of heavier boilerplate for small repos and templates.
- **MIT default with Apache-2.0 where warranted:** Low friction for small CLI tools, scripts and workspace templates, while keeping Apache-2.0 for larger multi-tool suites like `osrs-market-suite`.

## Decision and rationale

Adopt a consistent convention across owned public repositories:

| Rule | Standard |
| --- | --- |
| **File path & name** | Root `LICENSE` (uppercase, no extension), unmodified standard SPDX text |
| **Copyright line (MIT)** | `Copyright (c) <first-year> Austin Thompson` (single creation year) |
| **README footer** | `## License` followed by a one-line link to the root `LICENSE` (e.g., `Licensed under the MIT License.` or `Apache License 2.0.`) |
| **Per-file headers** | None; root `LICENSE` covers the repository |
| **Default license** | `MIT` for small tools, templates and workspace repos; `Apache-2.0` when an explicit patent grant and modification notices are desired |
| **Public boundary** | Keep secrets and personal notes out of licensed public repos (`private/` and `.gitignore`) |

Current assignments: `agentic-workspace` (MIT), `osrs-market-suite` (Apache-2.0), plus archived repositories `agentdash` (MIT, archived 2026-12-31) and `switchboard` (MIT, chosen 2026-12-24, archived 2026-12-31; see [DEC-004](DEC-004-retire-agentdash-switchboard.md)).

## Consequences, verification and revisit trigger

Verify each repository has a root `LICENSE` matching its `README.md` `## License` link. GitHub detects both SPDX texts automatically. Revisit the license choice for a repository before accepting external contributions (relicensing afterward requires contributor agreement), if a dependency introduces a conflicting license requirement, or if a repository becomes commercial or dual-licensed. Note that repository licenses cover original code and docs, not third-party IP or external data (such as OSRS/Jagex assets or live Wiki data).
