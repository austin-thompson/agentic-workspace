# Knowledge index

Use `python scripts/ws.py recall "personal state"` to find [the local storage decision](decisions/DEC-001-local-first.md). Check the cited source and current progress before relying on a note. Link new decisions here, date them inside the file metadata, and mark superseded notes with a relative link to the replacement.

Start with a question or decision. Use one topic per Markdown note, descriptive titles and relative links to related notes and back here. Add a link below when creating a note. Use prefixed sequential IDs: `PREF-NNN-topic.md`, `DEC-NNN-topic.md` and `LES-NNN-topic.md`.

- [Preferences](preferences/) document confirmed, non-sensitive working habits and scope.
  - [Keep dependencies shallow](preferences/PREF-002-shallow-dependencies.md) covers MVP scope, replaceable components and when to revisit scaling.
  - [Collaboration preferences](preferences/PREF-001-collaboration.md) cover planning discussions, implementation reports, conciseness norms, command examples, review and handoffs.
  - [Release tags and notes](preferences/PREF-003-release-tags.md) cover SemVer bump defaults, annotated tags, version alignment and concise release-note messages across repositories.
  - [Pull request format](preferences/PREF-004-pull-requests.md) covers PR titles, trivial vs. 1-screen PR Brief bodies, risk-ordered file review and verification reporting across repositories.
  - [Git commit guidance](preferences/PREF-005-git-commits.md) covers Conventional Commits, automatic local milestone commits, curated squash merges and reference rules across repositories.
- [Decisions](decisions/) use the [decision template](../templates/decision.md). Link replacements both ways and mark old records superseded.
  - [Phase 9 decisions](../planning/phase-9.md) record human initiation, scoped delivery and product ownership agreed on 2026-12-24.
  - [Phase 8 design](../planning/phase-8.md) records the merged tiered verification, type safety and extensible discovery design.
  - [Skill invocation and context](decisions/DEC-003-skill-invocation.md) defines when new skills should require an explicit request.
  - [Retire AgentDash and Switchboard](decisions/DEC-004-retire-agentdash-switchboard.md) records the transition to OpenCode + `opencode-quota` and archival of both companion repositories.
  - [User-selectable verification engines](decisions/DEC-005-verification-engines.md) keeps native Python permanently supported alongside optional Hobglobin acceleration over a single `config/checks.json` source of truth.
  - [Repository licensing convention](decisions/DEC-002-repository-licensing.md) records the root `LICENSE` and `README.md` standard (MIT default, Apache-2.0 for `osrs-market-suite`).
- [Repository README standard](../docs/principles.md#repository-readmes) covers the first-run path, verification and licensing.
- [Workspace housekeeping](../workflows/housekeeping.md) covers stale Git references, release checks, generated binaries, scratch files and completed handoffs.
- [Lessons](lessons/) capture symptoms, cause, fix and a repeatable check.
  - [GitHub Actions maintenance](../docs/principles.md#github-actions-maintenance) covers release pins, update cadence and runner deprecations.
  - [Reassess inherited architecture when the product changes](lessons/LES-001-product-pivot.md) gives a quick check for reuse decisions and handoffs.
  - [Separate sandbox failures from code defects](lessons/LES-002-sandbox-environment-failures.md) covers rerunning environment-shaped tool failures outside the sandbox before reporting them.
- [References](references/) record source, access date, relevance and when to recheck.
  - [Future ideas](../planning/future-ideas.md) keeps pre-repo concepts (such as the standalone crawler) separate until a repository is created.
  - Product roadmaps, specs, ADRs and research live in each owning repository (`ROADMAP.md` and flat `docs/`), currently `repo/osrs-market-suite`. See [product boundaries](../docs/principles.md#product-boundaries-and-repository-layout).

When revisiting a topic, merge duplicate guidance and check stale sources. Keep raw reports in [research](../research/) and private notes out of this index.

Record confirmed, reusable preferences here. Treat observed tendencies as tentative until confirmed and keep personal observations in ignored private storage. Scope technology choices to the project that made them.
