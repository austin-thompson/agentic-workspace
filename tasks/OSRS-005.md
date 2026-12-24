# OSRS-005 Offline Market

Status: complete
Repository: repo/osrs-market-suite
Revision: b0915ed1f5bd20fc67697921760ef81e2cf42462
Evidence: Market PR #4 and merged CI run 51094752393 passed.

[PR #4](https://github.com/austin-thompson/osrs-market-suite/pull/4) delivered search, separate trade ages and SQLite watchlist pins for eight simulated items. Both [hosted jobs](https://github.com/austin-thompson/osrs-market-suite/actions/runs/51094752393) passed at `f1f9c8b`. That commit and `b0915ed` on main have identical Git trees.

Six tests covered quote boundaries, missing data, storage failures, HTTP updates and persistence. Edge verified search by name and ID, empty results, keyboard focus, restart and unpinning. Rapid clicks during a pending save can be ignored.

See the [Market release record](OSRS-006.md) for live price work.
