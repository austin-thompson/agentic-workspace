# OSRS-005 Offline Market

[PR #4](https://github.com/austin-thompson/osrs-market-suite/pull/4) delivered search, separate trade ages and SQLite watchlist pins for eight simulated items. Both [hosted jobs](https://github.com/austin-thompson/osrs-market-suite/actions/runs/51094752393) passed at `f1f9c8b`.

Six tests covered quote boundaries, missing data, storage failures, HTTP updates and persistence. Edge verified search by name and ID, empty results, keyboard focus, restart and unpinning. Rapid clicks during a pending save can be ignored.

See the [handoff](OSRS-003-handoff.md) for live price work.
