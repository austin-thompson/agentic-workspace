# Schema 1 JSON contracts and field ownership

Phase 9.1 · [Command reference](commands.md) · [Phase 9 plan](../planning/phase-9.md)

Every `ws --json` command returns a single schema 1 JSON envelope. Workspace is the sole writer of workspace task records, local checkpoints and contract payloads. External clients consume the CLI output without writing workspace state files directly.

## Envelope contract (schema 1)

| Field | Type | Meaning |
| --- | --- | --- |
| `schema` | `int` (must be `1`, not `bool`) | Envelope version. Unknown versions must fail closed without mutating state. |
| `ok` | `bool` | `true` when `code == 0`, otherwise `false`. |
| `code` | `int` (not `bool`) | Matches the process exit status (`0` success, `1` operational error, `2` usage/unsupported). |
| `data` | `dict \| list \| null` | Command-specific payload. |
| `error` | `str \| null` | Diagnostic text when `ok` is `false`, otherwise `null`. |

### Compatibility rules

- **Unknown schema version:** Clients must treat any `schema != 1` (including missing or non-integer values) as unsupported, surface a clear read-only status, and stop without taking action or mutating files.
- **Forward-compatible fields:** Clients must ignore unrecognized optional keys inside `data` so additive schema 1 fields do not break older consumers.
- **No inferred authority:** No field in any JSON payload or Markdown task file grants permission for external actions (commits, pushes, PRs, merges, or live inference).

## Reader / writer ownership matrix

| Command (`ws --json ...`) | Required `data` fields | Writer | AgentDash | Switchboard |
| --- | --- | --- | --- | --- |
| `context` | `workspace`, `kind`, `project`, `projects`, `repository`, `branch`, `revision`, `dirty` | Workspace CLI | Read-only (project/branch context) | Read-only (project/root selection) |
| `tasks` (`task list`) | List of task summary rows (`id`, `title`, `stage`, `group`, `next`, `outcome`, `checkpoint_present`) | Workspace CLI | Read-only (queue/status display) | Read-only (task picker) |
| `handoff ID` / `task show ID` | `id`, `stage`, `group`, `next`, `acceptance`, `failures`, `checkpoint_present`, `outcome`, `evidence`, `repository`, `revision`, `pending_approval`, `recorded_next`, `warnings`, `record`, `handoff`, `history` | Workspace CLI (task Markdown + local checkpoint) | Read-only (progress, warnings, blockers) | Interactive caller (displays gate/next step; invokes `ws` CLI only with owner instruction) |
| `housekeeping [--remote]` | `repositories`, `online`, `complete`, `scratch_entries`, `findings`, `finding_count` | Workspace CLI | Read-only (health & drift indicators) | Read-only (pre-session health hint) |
| `lint` / `types` / `test` / `check --project ID` | `target`, `status`, `code`, `checks` (list of `{command, code, status, check}`) | Workspace CLI (`scripts/native.py`) | Read-only (check status) | Read-only (verification feedback) |

## Verification

Run `python -B tests/integration/json_contract.py` (included in `tests/integration/verify.py full` and `acceptance`) to validate live `ws --json` outputs and confirm both AgentDash and Switchboard client parsers handle synthetic tasks, extra optional fields, malformed envelopes and unknown schema versions safely.
