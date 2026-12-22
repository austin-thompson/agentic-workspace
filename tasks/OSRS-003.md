# Market review and product direction

Completed 2026-12-22 in `repo/osrs-market-suite`. See the [suite decision](../knowledge/decisions/2026-12-22-osrs-suite.md).

- **OSRS-001**. The [forecaster review](../research/2026-12-22-osrs.md) at `136b73d` assessed reuse, access constraints and product boundaries. Archival remains undecided.
- **OSRS-002**. The offline preview passed search, pin persistence and missing-history checks in Edge. Project ADR 0004 recorded the initial assessment.
- **OSRS-003**. ADR 0005 superseded the PostgreSQL reuse plan. Market runs locally with FastAPI and SQLite, isolated from the forecaster.

See the [implementation foundation](OSRS-004.md), [offline milestone](OSRS-005.md) and [current handoff](OSRS-003-handoff.md).
