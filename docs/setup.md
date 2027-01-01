# Fresh-machine setup guide

Use this runbook to set up `agentic-workspace` on a new machine (Windows, macOS or Linux/WSL). Core workspace operations require only Git and Python 3.10+.

> **Using an AI agent:** From the workspace root, tell your agent: `Follow docs/setup.md`. Agents must complete Step 1 (read-only probe) first, present one readiness summary and obtain explicit authorization before installing software or changing global configuration (PATH, PowerShell execution policy, `~/.config`, terminal settings or agent hooks).

## 1. Read-only preflight probe

Check what is already available before changing anything:

- **Environment:** OS, shell and terminal app (for example Windows Terminal, Git Bash, macOS Terminal or Linux/WSL).
- **Core runtimes:** `git`, `python` / `python3` (3.10+; on Windows confirm `python --version` resolves to a real interpreter rather than the Microsoft Store `WindowsApps` alias), `ws` launcher and `gh` (`gh auth status`).
- **Workspace state:** clean Git status, local directories (`repo/`, `worktrees/`, `scratch/`, `private/`), registered clones listed in [config/repos.yaml](../config/repos.yaml) and optional `.venv` static-check tools.
- **Coding-agent client:** `opencode --version`, `opencode plugin list`, `opencode auth list`, and optional `agy --version` (if using Antigravity ACP).
- **Optional toolchains & companions:** project-specific virtual environments from [config/checks.json](../config/checks.json), `gh-dash` + `~/.config/gh-dash/config.yml`, and Nerd Font + terminal font setting.

## 2. Grouped approval checkpoint (for agents)

Summarize **Ready** vs. **Missing** items in two groups and ask once for authorization before installing or modifying machine config:

1. **Core workspace:** missing Python 3.10+, `bootstrap.py --clone`, `setup_ws.py`, Windows PowerShell `RemoteSigned` policy (optional), workspace `.venv` (`requirements-checks.txt`) and `gh`.
2. **Coding-agent client & optional companions:** `opencode` + global plugins (interactive provider login stays with the owner), per-project virtual environments, `gh-dash` extension, and `CaskaydiaMono Nerd Font` + terminal default font.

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

   # Optional: activate repository-local pre-commit guardrails (.githooks/pre-commit; no global Git config):
   python scripts/bootstrap.py --install-hooks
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

## 4. Coding-agent setup (OpenCode)

OpenCode V2 is the primary coding-agent client for this workspace (see [DEC-004](../knowledge/decisions/DEC-004-retire-agentdash-switchboard.md)). No project-local `opencode.json` is required—launching `opencode` from the `agentic-workspace` root automatically discovers `AGENTS.md` and workspace skills in `.agents/skills/`.

Verified baseline (2026-12-31): OpenCode `v2.7.0`, `@anthonyhaussman/opencode-agy-auth` (`google-agy` `v1.6.7`), and `@slkiser/opencode-quota` (`v6.7.1`, default settings).

1. **Install OpenCode V2** (Git Bash on Windows, or Bash on macOS/Linux):
   ```bash
   curl -fsSL https://opencode.ai/v2/install | bash
   ```
   - Alternatives: `brew install anomalyco/tap/opencode-v2` (macOS/Linux), `npm install -g @opencode/cli`, or native PowerShell/CMD `winget install --id Anomaly.OpenCode --exact` (WinGet releases can lag slightly behind latest).
   - If you plan to use Antigravity models (`google-agy-acp`), ensure the Antigravity CLI (`agy`) is also installed and signed in on `PATH`.
2. **Install global plugins** (adds both to `~/.config/opencode/opencode.json` and hot-reloads; no restart needed):
   ```bash
   opencode plugin add @anthonyhaussman/opencode-agy-auth
   opencode plugin add @slkiser/opencode-quota
   ```
   - `opencode-quota` runs on defaults without a custom `~/.config/opencode/opencode-quota/settings.jsonc`.
   - No MCP servers are required by default.
3. **Sign in to providers** (interactive—run directly in your terminal, not via an agent; you can also do this inside the TUI with `/connect`):
   - **OpenAI (`openai`):**
     ```bash
     opencode auth login openai
     ```
     Select **Sign in with ChatGPT** (OAuth for ChatGPT Plus/Pro, or legacy Codex sign-in) and complete the browser/code prompt—or pick API key (`opencode auth login openai --method key`) if using a direct API key.
   - **Antigravity CLI (ACP) (`google-agy-acp`):**
     Make sure `agy` is installed on `PATH` and signed in, and that `@anthonyhaussman/opencode-agy-auth` was added in Step 2, then run:
     ```bash
     opencode auth login
     ```
     Select **Antigravity CLI (ACP)** from the picker and follow the prompts to connect it.
   - **Verify and manage accounts:**
     ```bash
     opencode auth list
     ```
     Confirm both **OpenAI** and **Antigravity CLI (ACP)** show `stored` (use `opencode auth switch` / `opencode auth logout` or `/connect` in the TUI to manage accounts later; never share or commit `opencode auth export` output).
4. **Launch in the workspace** (from the `agentic-workspace` root):
   ```bash
   opencode
   ```
   - Confirm workspace skills and slash commands load (for example `/autopsy`, `/recall`, `/simplify`, `/deliver`) and run `ws skills check` to verify cross-client skill registration offline. Check that the `opencode-quota` sidebar shows both `openai` and `google-agy-acp`.
   - Background role commands (`/research`, `/xreview`, `/creview`, `/deepreview`, `/diagnose`, `/critique`) route through machine-local provider-neutral agents under `~/.config/opencode/agents/` (`research`, `reviewer`, `routine-reviewer`, `specialist`). Fresh clones without personal OpenCode agent config still support all current-session skills and `ws` commands cleanly.

## 5. Optional per-repo toolchains & companion tools

Check [config/checks.json](../config/checks.json) for each registered project's native check commands (Python `.venv` for the workspace and `osrs-market-suite`).

### Optional companion tools (`gh-dash` + Nerd Font)

1. **`gh-dash`:** requires an authenticated `gh` CLI.
   ```bash
   gh extension install dlvhdr/gh-dash
   ```
2. **Nerd Font & terminal font:** install `CaskaydiaMono Nerd Font` (`CascadiaMono.zip` from `ryanoasis/nerd-fonts` releases) and set your terminal default font to `"CaskaydiaMono Nerd Font"` (or `"CaskaydiaMono Nerd Font Mono"` if glyphs clip). On Windows Terminal, update `profiles.defaults.font.face` in `settings.json`.

## 6. Fresh-PATH verification

Open a new terminal window so updated PATH entries take effect, then verify from the workspace root:

```bash
ws doctor
ws morning
```

If you installed OpenCode, also verify:

```bash
opencode --version
opencode plugin list
opencode auth list
```

If you installed `gh-dash`, also verify:

```bash
gh dash --version
```

For full disposable-repository verification, run `python -B tests/integration/verify.py acceptance` (see [verification guide](verification.md)).
