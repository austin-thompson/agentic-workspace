# Market handoff

M1 shipped in [PR #4](https://github.com/austin-thompson/osrs-market-suite/pull/4). [Offline verification](OSRS-005.md) used simulated data. Live access remains unverified.

Start with `repo/osrs-market-suite/context/ROADMAP.md` for product scope and `context/MARKET.md` for data conventions. Follow the project README to run Market.

For M2, verify provider usage and attribution requirements before live requests. Test offline startup, cached data, refresh failure and recovery with pins intact. Track trade ages separately from the last successful sync.
