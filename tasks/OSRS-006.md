# Market live prices, history and MVP release

Status: complete
Repository: repo/osrs-market-suite

The [offline milestone](OSRS-005.md) shipped in [PR #4](https://github.com/austin-thompson/osrs-market-suite/pull/4). Preserve user pins and the offline catalogue.

Evidence: [M2 live prices](https://github.com/austin-thompson/osrs-market-suite/pull/9) (`04434b9`), [M3 complete MVP](https://github.com/austin-thompson/osrs-market-suite/pull/10) (`e99bc11`), and [version bump to 0.4](https://github.com/austin-thompson/osrs-market-suite/pull/11) (`cde9921`) merged. Published prerelease [v0.4.0-alpha](https://github.com/austin-thompson/osrs-market-suite/releases/tag/v0.4.0-alpha) after tag CI passed ([run 51492831702](https://github.com/austin-thompson/osrs-market-suite/actions/runs/51492831702)). Live human testing passed for both M2 and M3.

Start with `repo/osrs-market-suite/context/ROADMAP.md` for product scope and `context/MARKET.md` for data conventions. Follow the project README to run Market (`--offline` keeps the simulated 8-item catalogue).

M3 delivers idempotent `price_history` storage, `GET /items/{item_id}/history` (`5m`, `1h`, `6h`, `24h`), DOM-safe inline SVG charts (average high/low + volume), sortable table columns (missing values always last), and per-page pagination (`10`, `25`, `50`, `100`, `250`; default `10`).

After a week of everyday price checks, decide whether to prioritize post-MVP friction (verified margins, buy limits, official news links, alerts, event markers) or evaluate Intelligence / Portfolio / Research.
