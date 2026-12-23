# Verification guide

Use Git, Bash and Python 3.10+ (python on Windows, python3 on Linux). Run from the root.

| Command | Scope |
| --- | --- |
| `bash scripts/verify.sh preflight` | Live Git boundaries and health, requires local projects |
| `bash scripts/verify.sh targeted` | Clean fixture, bootstrap twice, scripts, registry, skill metadata, client imports, preferences and links |
| `bash scripts/verify.sh full` | Targeted plus synthetic projects, worktrees, staging, task IDs, delivery evidence and health failure paths |
| `bash scripts/verify.sh acceptance` | Full plus negative controls, checkpoint recovery and [cross-process transfer](../tests/integration/interoperability.py) with and without scratch state |

Run the [client walkthrough](../tests/scenarios/acceptance.md#cross-client-acceptance) separately. Offline checks exercise files and CLI behavior. Only the live client can demonstrate that it applied the communication preferences.

The default is full. Exit zero means the selected checks passed. Run acceptance before handing off a task. Record the failing command, cause and remaining risk on failure.

The [harness](../tests/integration/verify.py) copies tracked and nonignored candidate files from the documented workspace areas into a temporary Git repository. It creates synthetic commits and a local clone there. It excludes real project trees and private state. Only use trusted candidate code. A temporary directory provides test isolation, not a security sandbox. CI checks committed content. Local tests also see unstaged files.

The registry and skills use constrained plain YAML formats. Checks cover those formats and relative inline link destinations, excluding fragments and remote URLs. File snapshots compare names and bytes. They do not check ACLs or timestamps. Synthetic staging checks ignore behavior and cannot detect arbitrary secrets. Review staged diffs separately.

## GitHub setup after authorization

[CI](../.github/workflows/ci.yml) runs acceptance on hosted Windows and Ubuntu for pull requests, pushes to main and manual runs. It requests read-only contents and leaves checkout credentials unpersisted. No deployment or secrets needed.

After both jobs have run successfully, require them on main, require PRs, disable force pushes and deletion, and restrict bypass. Check plan availability and avoid requiring an unavailable second human. Review changes to governance, tests and CI independently against the base branch. A PR can change its own checks. Local success does not prove hosted runner behavior.

Complete the [manual scenarios](../tests/scenarios/acceptance.md) before declaring the phase accepted.
