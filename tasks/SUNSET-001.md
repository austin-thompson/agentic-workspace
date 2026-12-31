# SUNSET-001 Clean up retired AgentDash and Switchboard on second machine

Status: active

- **Priority:** Medium
- **Repository:** `.` (local machine cleanup outside Git + workspace `repo/` directory)
- **Context:** [DEC-004](../knowledge/decisions/DEC-004-retire-agentdash-switchboard.md) retired `agentdash` and `switchboard` in favor of OpenCode + `opencode-quota`. Both GitHub repositories are archived and deregistered from `config/repos.yaml` and `config/checks.json`.
- **Scope:** Remove leftover local `agentdash` hooks, installed binary, cache spool and local `repo/agentdash` / `repo/switchboard` clones on the second machine, then delete this task file once verified.

## Instructions for the agent or owner on the second machine

Run these steps in Bash (Git Bash on Windows, or Bash on macOS/Linux) from the `agentic-workspace` root.

### 1. Pull latest workspace state and check for unpushed local work

```bash
git pull --ff-only
for d in repo/agentdash repo/switchboard; do
  if [ -d "$d" ]; then
    echo ">>> $d"
    git -C "$d" status -sb
    git -C "$d" branch -vv
    git -C "$d" stash list
  fi
done
```

Stop and ask the owner before deleting either directory if `status`, `branch`, or `stash` shows uncommitted or unpushed local work.

### 2. Uninstall `agentdash` hooks, binary and cache spool (ask for authorization first if run by an agent)

Preview and remove managed hooks from `~/.codex/hooks.json` and `~/.gemini/config/hooks.json`:

```bash
if command -v agentdash >/dev/null 2>&1; then
  agentdash uninstall --dry-run
  printf 'y\n' | agentdash uninstall
fi
```

Inspect `~/.codex/` and `~/.gemini/config/` and remove the `.bak.*` backup files created by `agentdash uninstall` once you verify the remaining JSON is valid.

Remove the installed Go binary and local event spool:

```bash
# Installed binary (Windows: agentdash.exe, macOS/Linux: agentdash)
GOBIN_DIR="$(go env GOBIN 2>/dev/null || true)"
[ -z "$GOBIN_DIR" ] && GOBIN_DIR="$(go env GOPATH 2>/dev/null)/bin"
rm -f "$GOBIN_DIR/agentdash" "$GOBIN_DIR/agentdash.exe" "$HOME/go/bin/agentdash" "$HOME/go/bin/agentdash.exe"

# Local event spool cache (runs safely if absent)
[ -n "${LOCALAPPDATA:-}" ] && rm -rf "$LOCALAPPDATA/agentdash"
rm -rf "$HOME/Library/Caches/agentdash" "$HOME/.cache/agentdash"
```

### 3. Delete the retired local clones

```bash
rm -rf repo/agentdash repo/switchboard
```

### 4. Verify cleanup

```bash
command -v agentdash || echo "agentdash binary removed"
grep -rn "agentdash" "$HOME/.codex/hooks.json" "$HOME/.gemini/config/hooks.json" 2>/dev/null || echo "no agentdash hooks remaining"
ls -la repo/
ws doctor
ws --json housekeeping
```

Expect:
- `agentdash` is not on `PATH` and no `agentdash` hooks remain in `~/.codex/hooks.json` or `~/.gemini/config/hooks.json`.
- `repo/` no longer contains `agentdash` or `switchboard`.
- `ws doctor` passes and `ws --json housekeeping` tracks only `.` and `repo/osrs-market-suite`.

### 5. Remove this cleanup handoff file after confirmation

Once all verification checks pass **and the owner explicitly confirms the second-machine cleanup succeeded**:

1. Create a short feature branch in `agentic-workspace` (for example, `chore/remove-sunset-001`).
2. Delete `tasks/SUNSET-001.md`.
3. Run `ws doctor` and `python -B tests/integration/verify.py targeted`.
4. Commit, push, open a trivial PR, merge after required checks pass, and prune the local branch.

## Completion criteria

- [ ] No uncommitted or unpushed work lost in `repo/agentdash` or `repo/switchboard`.
- [ ] `agentdash` hooks, binary, and local spool cache removed.
- [ ] Local `repo/agentdash` and `repo/switchboard` directories removed.
- [ ] `ws doctor` and `ws --json housekeeping` pass cleanly.
- [ ] Owner confirmed cleanup succeeded and `tasks/SUNSET-001.md` deleted from `agentic-workspace`.
