# Fresh-machine setup guide

Use this runbook to set up `agentic-workspace` on a new machine (Windows, macOS or Linux/WSL). Core workspace operations require only Git and Python 3.10+.

> **Using an AI agent:** From the workspace root, tell your agent: `Follow docs/setup.md`. Agents must complete Step 1 (read-only probe) first, present one readiness summary and obtain explicit authorization before installing software or changing global configuration (PATH, PowerShell execution policy, `~/.config`, terminal settings or agent hooks).

## 1. Read-only preflight probe

Check what is already available before changing anything:

- **Environment:** OS, shell and terminal app (for example Windows Terminal, Git Bash, macOS Terminal or Linux/WSL).
- **Core runtimes:** `git`, `python` / `python3` (3.10+; on Windows confirm `python --version` resolves to a real interpreter rather than the Microsoft Store `WindowsApps` alias), `ws` launcher and `gh` (`gh auth status`).
- **Workspace state:** clean Git status, local directories (`repo/`, `worktrees/`, `scratch/`, `private/`), registered clones listed in [config/repos.yaml](../config/repos.yaml) and optional `.venv` static-check tools.
- **Optional toolchains & companions:** Go (1.26+ for `agentdash`), Rust/Cargo (for `switchboard`), `agentdash`, `gh-dash` + `~/.config/gh-dash/config.yml`, Nerd Font + terminal font setting and optional agent hooks.

## 2. Grouped approval checkpoint (for agents)

Summarize **Ready** vs. **Missing** items in two groups and ask once for authorization before installing or modifying machine config:

1. **Core workspace:** missing Python 3.10+, `bootstrap.py --clone`, `setup_ws.py`, Windows PowerShell `RemoteSigned` policy (optional), workspace `.venv` (`requirements-checks.txt`) and `gh`.
2. **Optional companion bundle:** Go / Rust toolchains, `agentdash` build/install, `gh-dash` extension + starter config, `CaskaydiaMono Nerd Font` + terminal default font and optional `agentdash` hooks.

## 3. Core workspace setup

Run from the workspace root in Git Bash on Windows or Bash on macOS and Linux (use `python3` on Linux/WSL).

1. **Install Git and Python 3.10+** if missing.
   - Windows: `winget install --id Python.Python.3.13 --exact` (native PowerShell or Command Prompt).
   - macOS / Linux: install via `brew` or your distro package manager.
2. **Bootstrap local directories and clone registered projects:**
   ```bash
   # Offline directories + root fetch.prune only:
   python scripts/bootstrap.py

   # Or also clone missing repos listed in config/repos.yaml using workspace origin:
   python scripts/bootstrap.py --clone
   ```
   `--clone` preserves SSH vs. HTTPS from the workspace's `origin` remote, enables `fetch.prune` on newly cloned child repositories, skips existing clones and refuses to overwrite non-empty directories. If a registered repository lives under a different GitHub owner or host, clone it manually into `repo/<name>` first.
3. **Install the global `ws` launcher (optional, once per environment):**
   ```bash
   python scripts/setup_ws.py
   ```
   See [command setup and removal](commands.md#setup-and-removal) for PATH details and WSL separation.
   - **Windows PowerShell note:** if running `ws` fails with a script execution policy error, either use Git Bash / `ws.cmd` or authorize (native PowerShell):
     ```powershell
     Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
     ```
4. **Optional workspace static-check environment (`ws lint`, `ws types`):**
   ```bash
   python -m venv .venv
   .venv/Scripts/python -m pip install -r requirements-checks.txt   # Linux/macOS: .venv/bin/python
   ```
5. **Optional GitHub CLI (`gh`):** install `gh` and run `gh auth login` only when using hosted PR workflows or `gh-dash`.

## 4. Optional per-repo toolchains & companion tools

Check [config/checks.json](../config/checks.json) for each registered project's native check commands (Python `.venv` for workspace and `osrs-market-suite`, Go for `agentdash`, Rust/Cargo for `switchboard`).

### Companion TUI bundle (`agentdash` + `gh-dash` + Nerd Font)

1. **`agentdash`:** requires Go 1.26+ (`winget install --id GoLang.Go --exact` on Windows). Follow `repo/agentdash/README.md` to build the local repo binary and install to `go/bin`:
   ```bash
   cd repo/agentdash
   CGO_ENABLED=0 go build -trimpath -o bin/agentdash.exe ./cmd/agentdash   # macOS/Linux: bin/agentdash
   CGO_ENABLED=0 go install -trimpath ./cmd/agentdash
   ```
   Ensure `$(go env GOPATH)/bin` (or `GOBIN`) is on PATH.
2. **`gh-dash`:** requires an authenticated `gh` CLI.
   ```bash
   gh extension install dlvhdr/gh-dash
   mkdir -p ~/.config/gh-dash
   cp repo/agentdash/examples/gh-dash/config.yml ~/.config/gh-dash/config.yml
   ```
3. **Nerd Font & terminal font:** install `CaskaydiaMono Nerd Font` (`CascadiaMono.zip` from `ryanoasis/nerd-fonts` releases) and set your terminal default font to `"CaskaydiaMono Nerd Font"` (or `"CaskaydiaMono Nerd Font Mono"` if glyphs clip). On Windows Terminal, update `profiles.defaults.font.face` in `settings.json`. To skip installing a font, set `AGENTDASH_PLAIN_ICONS=1` or pass `--plain-icons`.
4. **Optional activity hooks:** run `agentdash setup --dry-run`, then `agentdash setup` and `agentdash doctor` (see `repo/agentdash/docs/hooks.md` for details and manual configuration of `~/.gemini/config/hooks.json` and `~/.codex/hooks.json`). Codex quota rows appear once a Codex CLI session creates `~/.codex/sessions`.

## 5. Fresh-PATH verification

Open a new terminal window so updated PATH entries take effect, then verify from the workspace root:

```bash
ws doctor
ws morning
```

If you installed the companion TUI bundle, also verify:

```bash
agentdash --demo --once
gh dash --version
```

For full disposable-repository verification, run `python -B tests/integration/verify.py acceptance` (see [verification guide](verification.md)).
