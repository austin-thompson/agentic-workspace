# Keep dependencies shallow

2026-12-22 · [Knowledge index](../index.md) · Observed during OSRS Market Suite planning (`repo/osrs-market-suite/docs/adr-0001-suite-boundaries.md`).

For early product design, keep the first useful workflow small while preserving a path to future changes. Favor a shallow dependency graph and straightforward ways to replace components. Discuss scaling early and record what would justify it. Keep hypothetical infrastructure off the immediate roadmap.

When proposing an abstraction, name the change it would isolate. For example, a refresh operation callable manually or on a timer can move to a worker later. When proposing a dependency, explain the current benefit, what else it brings in and the cost of replacing it.

For a suite, distinguish the first product's acceptance criteria from future products and their reasons to exist. Revisit shared infrastructure when another product has a concrete use for it.

These are design preferences. The choice of SQLite, FastAPI and local hosting belongs to the Market project.
