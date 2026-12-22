# Workspace architecture

The workspace owns operating instructions, reusable skills, workflows, scripts and shareable notes. Git stores that portable state. The [registry](../config/repos.yaml) identifies independent clones using relative paths, remote aliases and default branches. A fresh checkout needs bootstrap and separately restored projects before live health can pass.

Git Bash runs bootstrap, health and verification. Python 3.10+ standard library handles fixture isolation, file snapshots and JSON checkpoints. Only verification and checkpointing require Python. There is no background process. A human or agent follows the [loop](../workflows/development-loop.md).

One writer owns each task. Durable progress lives in [planning](../planning/current.md). Machine-local checkpoints and evidence live under ignored scratch. Local projects, credentials and worktrees stay outside workspace history.

See [principles](principles.md), [contract](workspace-contract.md) and [verification](verification.md).
