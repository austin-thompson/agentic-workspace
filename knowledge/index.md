# Knowledge index

Use `bash scripts/ws recall "personal state"` to find [the local storage decision](decisions/2026-12-21-local-first.md). Check the cited source and current progress before relying on a note. Link new decisions here, date them, and mark superseded notes with a relative link to the replacement.

Start with a question or decision. Use one topic per Markdown note, descriptive titles and relative links to related notes and back here. Add a link below when creating a note. Use `YYYY-MM-DD-topic.md` for dated records.

- [Preferences](preferences/) document confirmed, non-sensitive working habits and scope.
  - [Keep dependencies shallow](preferences/2026-12-22-shallow-dependencies.md) covers MVP scope, replaceable components and when to revisit scaling.
  - [Collaboration preferences](preferences/2026-12-22-collaboration.md) cover planning discussions, implementation reports, command examples, review and handoffs.
  - [Release tags and notes](preferences/2026-12-22-release-tags.md) cover annotated tags, version alignment and concise release-note messages across repositories.
- [Decisions](decisions/) use the [decision template](../templates/decision.md). Link replacements both ways and mark old records superseded.
  - [Phase 9 decisions](../planning/phase-9.md) record human initiation, scoped delivery and product ownership agreed on 2026-12-24.
  - [Phase 8 design](../planning/phase-8.md) proposes tiered verification, type safety and extensible discovery.
  - [Skill invocation and context](decisions/2026-12-24-skill-invocation.md) defines when new skills should require an explicit request.
  - [Repository licensing convention](decisions/2026-12-22-repository-licensing.md) records the root `LICENSE` and `README.md` standard (MIT default, Apache-2.0 for `osrs-market-suite`).
- [Repository README standard](../docs/principles.md#repository-readmes) covers the first-run path, verification and licensing.
- [Workspace housekeeping](../workflows/housekeeping.md) covers stale Git references, release checks, generated binaries, scratch files and completed handoffs.
- [Lessons](lessons/) capture symptoms, cause, fix and a repeatable check.
  - [GitHub Actions maintenance](../docs/principles.md#github-actions-maintenance) covers release pins, update cadence and runner deprecations.
  - [Reassess inherited architecture when the product changes](lessons/2026-12-22-product-pivot.md) gives a quick check for reuse decisions and handoffs.
- [References](references/) record source, access date, relevance and when to recheck.
  - [Switchboard plan](../planning/switchboard.md) covers concurrent sessions and billing review. The [M2.5 proposal](../planning/switchboard.md#m25-workspace-integration-proposal) covers project discovery and shared context permissions. [Future ideas](../planning/future-ideas.md) keeps the crawler separate.
  - [Switchboard feasibility](../research/2026-12-23-switchboard.md) distinguishes native client support from included subscription usage.
- [OSRS tool suite](decisions/2026-12-22-osrs-suite.md) records the four tools, integration conventions and pre-M2 archive decision. The [Market foundation](../tasks/OSRS-004.md) covers setup and verification. See the [price utility review](../research/2026-12-22-osrs.md) for backend reuse and product boundaries.

When revisiting a topic, merge duplicate guidance and check stale sources. Keep raw reports in [research](../research/) and private notes out of this index.

Record confirmed, reusable preferences here. Treat observed tendencies as tentative until confirmed and keep personal observations in ignored private storage. Scope technology choices to the project that made them.
