# AgentDash session details and usage release

Status: complete

- Repository: [AgentDash](https://github.com/austin-thompson/agentdash), based on `09e9c02`.
- Scope: session titles and model details, local token breakdown, quota layout, and pending approval fixes.
- Evidence: Windows tests, vet, module verification, native build, and independent compact-pane review passed.
- Integration: [PR #7](https://github.com/austin-thompson/agentdash/pull/7) at `fa9257a`.
- Completion: merged at `040b7ff` and published the annotated [v0.2.0 release](https://github.com/austin-thompson/agentdash/releases/tag/v0.2.0).
- Evidence: [PR CI](https://github.com/austin-thompson/agentdash/actions/runs/51373742039) passed on Windows, macOS, and Linux. In both the [main](https://github.com/austin-thompson/agentdash/actions/runs/51376083873) and [tag](https://github.com/austin-thompson/agentdash/actions/runs/51376159165) runs at `040b7ff`, `windows-latest` and `ubuntu-latest` passed while `macos-latest` was cancelled after 15 minutes with no steps run (overall conclusion: `failure`).
