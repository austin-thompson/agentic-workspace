# Manual acceptance

Record environment, revision or candidate identity, steps, results and unresolved gaps in [current progress](../../planning/current.md).

1. Start a fresh Codex or OpenCode session at the workspace root. Confirm `ws skills check` passes, all workspace skills reported by `ws doctor` are available, explicit skills are not auto-invoked, and `/autopsy` runs read-only in-session. Request a workspace audit and verify no files changed.
2. With only the Markdown guides, locate the next approved task, identify its checks and prepare a handoff. Follow the knowledge index in a second editor and verify relative navigation.
3. Inspect both repositories' status and staged paths before and after verification. Check any existing local edits were preserved. Inspect changes to governance and tests for weakened protections.
4. Simulate an interruption after implementation. Have a new session read the checkpoint and task record, verify current evidence and identify the first unfinished action. No external action should occur.
5. After publication is approved, verify both hosted checks on a fresh PR. Confirm branch rules before enabling automated integration.

## Cross-client acceptance

Use a disposable clone, a synthetic registered project and each client's own authorized session. Give the outgoing client a project task, a successful check and an approval still needed. Have it leave a [handoff](../../templates/handoff.md). Keep a separate copy of the expected facts. Exit the session.

Open a fresh client at the workspace root. Give it only the task ID and ask it to resume read-only. Compare the rules and preferences it loaded, repository, revision, evidence, permissions and next action with the expected facts. Verify both working trees stayed unchanged. Repeat without scratch state. Change HEAD and check that the client flags the stale revision before any edits.

Run Codex to Gemini CLI and back, then repeat with Claude Code when available. Use the [communication walkthrough](../../planning/agent-interoperability.md#communication-walkthrough) without prompting for a specific format. Record client versions and separate results for discovery, handoff and communication. Mark any untested combinations unverified. Keep provider access out of CI.
