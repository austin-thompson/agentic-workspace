# OSRS-004 Market foundation

[PR #3](https://github.com/austin-thompson/osrs-market-suite/pull/3) isolated the local Market runtime and its dependencies in `market/`. The forecaster and its data stayed intact.

Fresh environment checks, Ruff and two startup tests passed. The app served the UI and health endpoint and rejected an invalid port. Both [hosted jobs](https://github.com/austin-thompson/osrs-market-suite/actions/runs/51089472546) passed at `c1bc62f`.

Next delivered milestone was [offline Market](OSRS-005.md).
