# Market handoff

Repository: repo/osrs-market-suite
Revision: b7faab325668ce0815c4e34962d5732812733cd8
Local edits: none
Evidence: [Pre-M2 cleanup](https://github.com/austin-thompson/osrs-market-suite/pull/6) merged and [CI passed](https://github.com/austin-thompson/osrs-market-suite/actions/runs/51105518853).
Pending approval: Confirm scope before starting M2.
Next: Check provider guidance and attribution before live access.

M1 shipped in [PR #4](https://github.com/austin-thompson/osrs-market-suite/pull/4). [Offline verification](OSRS-005.md) used simulated data. Live access remains unverified.

Start with `repo/osrs-market-suite/context/ROADMAP.md` for product scope and `context/MARKET.md` for data conventions. Follow the project README to run Market.

For M2, verify provider usage and attribution requirements before live requests. Test offline startup, cached data, refresh failure and recovery with pins intact. Track trade ages separately from the last successful sync.
