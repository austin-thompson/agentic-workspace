# Market review and product direction

Status: complete
Repository: repo/osrs-market-suite
Evidence: [Suite decision](../knowledge/decisions/2026-12-22-osrs-suite.md) and project ADR 0005.

Review completed 2026-12-22. The linked handoff covers the next product decision.

- **OSRS-001**. The [forecaster review](../research/2026-12-22-osrs.md) at `136b73d` assessed reuse, access constraints and product boundaries. Archival remains undecided.
- **OSRS-002**. The offline preview passed search, pin persistence and missing-history checks in Edge. Project ADR 0004 recorded the initial assessment.
- **OSRS-003**. ADR 0005 superseded the PostgreSQL reuse plan. Market runs locally with FastAPI and SQLite, isolated from the forecaster.

See the [implementation foundation](OSRS-004.md), [offline milestone](OSRS-005.md) and [current handoff](OSRS-006-handoff.md).
