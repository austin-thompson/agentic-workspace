# AgentDash session details and usage release

Status: complete
Repository: repo/agentdash
Revision: 040b7ff4b41d89081ba89b8995907c47ffbb1929
Evidence: [PR #7](https://github.com/austin-thompson/agentdash/pull/7) merged at `040b7ff`. The [v0.2.0 release](https://github.com/austin-thompson/agentdash/releases/tag/v0.2.0) points to that merge.

- Changes from `09e9c02` through PR head `fa9257a` included session titles and model details, local token breakdown, quota layout, and pending approval fixes.
- Windows tests, vet, module verification, native build, and independent compact-pane review passed.
- [PR CI](https://github.com/austin-thompson/agentdash/actions/runs/51373742039) passed on Windows, macOS, and Linux. The [main rerun](https://github.com/austin-thompson/agentdash/actions/runs/51376083873/attempts/2) and [tag rerun](https://github.com/austin-thompson/agentdash/actions/runs/51376159165/attempts/3) at `040b7ff` passed on all three platforms. GitHub reported hosted macOS runner capacity constraints on the earlier attempts. Retrying the cancelled jobs required no code changes.
