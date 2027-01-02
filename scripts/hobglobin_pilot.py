#!/usr/bin/env python3
"""Optional Level 2 instrumented launcher for Hobglobin T5 live workflow testing.

Wraps the native Hobglobin binary, preserves stdout/stderr/exit code verbatim,
isolates per-repository pilot configs at each repository root (via local
`.git/info/exclude`), and records lightweight local-only invocation metrics
under `scratch/hobglobin-pilot/` (Git-ignored).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
HOBGLOBIN_REPO = WORKSPACE_ROOT / "repo" / "hobglobin"
PILOT_DIR = WORKSPACE_ROOT / "scratch" / "hobglobin-pilot"
INVOCATIONS_LOG = PILOT_DIR / "invocations.jsonl"
TASKS_LOG = PILOT_DIR / "tasks.jsonl"
LEGACY_CONFIGS_DIR = PILOT_DIR / "configs"
PILOT_CONFIG_NAME = "hobglobin.pilot.toml"

_CONFIG_SUBCOMMANDS = {
    "check",
    "rules",
    "enforce",
    "impact",
    "plan",
    "explain",
    "baseline",
    "history",
    "log",
    "doctor",
}

_TOKEN_RE = re.compile(
    r"""'s|'t|'re|'ve|'m|'ll|'d| ?[A-Za-z_][A-Za-z0-9_]*| ?[0-9]+| ?[^\sA-Za-z0-9_]+|\s+"""
)
_SHADOW_MISSED_RE = re.compile(r"Missed regressions:\s*(\d+)")
_SHADOW_VERDICT_RE = re.compile(r"\b(SAFE|UNSAFE)\b")


def estimate_tokens(text: str) -> int:
    """Fast deterministic zero-dependency subword token estimate."""
    return len(_TOKEN_RE.findall(text)) if text else 0


def default_bin_dir() -> Path:
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            return Path(local_app) / "agentic-workspace" / "bin"
    return Path.home() / ".local" / "bin"


def native_binary_path(bin_dir: Path | None = None) -> Path:
    override = os.environ.get("HOBGLOBIN_BIN", "").strip()
    if override:
        return Path(override)
    folder = bin_dir or default_bin_dir()
    name = "hobglobin-native.exe" if os.name == "nt" else "hobglobin-native"
    return folder / name


def env_with_blood() -> dict[str, str]:
    env = os.environ.copy()
    extra: list[str] = []
    if os.name == "nt":
        local_app = env.get("LOCALAPPDATA", "")
        if local_app:
            blood_bin = Path(local_app) / "Programs" / "Blood" / "bin"
            if blood_bin.is_dir():
                extra.append(str(blood_bin))
        llvm_bin = Path("C:/Program Files/LLVM/bin")
        if llvm_bin.is_dir():
            extra.append(str(llvm_bin))
    if extra:
        env["PATH"] = os.pathsep.join(extra) + os.pathsep + env.get("PATH", "")
    return env


def detect_repo_root(cwd: Path) -> Path:
    res = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode == 0 and res.stdout.strip():
        return Path(res.stdout.strip()).resolve()
    return cwd.resolve()


def detect_task_id(repo_root: Path) -> str:
    """Return explicit HOBGLOBIN_TASK_ID or auto-correlate from active feature branch."""
    explicit = os.environ.get("HOBGLOBIN_TASK_ID", "").strip()
    if explicit:
        return explicit
    res = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    branch = res.stdout.strip() if res.returncode == 0 else ""
    if branch and branch not in {"main", "master"}:
        return f"branch:{branch}"
    return ""


def ensure_git_info_exclude(repo_root: Path, entries: list[str]) -> bool:
    """Add local-only ignore entries to `.git/info/exclude` without touching tracked files."""
    res = subprocess.run(
        ["git", "rev-parse", "--git-path", "info/exclude"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        return False
    exclude_path = Path(res.stdout.strip())
    if not exclude_path.is_absolute():
        exclude_path = (repo_root / exclude_path).resolve()
    exclude_path.parent.mkdir(parents=True, exist_ok=True)
    existing = (
        exclude_path.read_text(encoding="utf-8") if exclude_path.is_file() else ""
    )
    existing_lines = {ln.strip() for ln in existing.splitlines()}
    missing = [e for e in entries if e not in existing_lines]
    if not missing:
        return True
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    with exclude_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(prefix + "\n".join(missing) + "\n")
    return True


def resolve_pilot_config(
    cwd: Path, repo_root: Path, argv: list[str]
) -> tuple[list[str], Path | None]:
    """Auto-inject repo-root pilot config when no local hobglobin.toml or --config is given."""
    if not argv or argv[0] not in _CONFIG_SUBCOMMANDS:
        return argv, None
    if "--config" in argv:
        idx = argv.index("--config")
        if idx + 1 < len(argv):
            return argv, Path(argv[idx + 1]).resolve()
        return argv, None
    local_cfg = cwd / "hobglobin.toml"
    if local_cfg.is_file():
        return argv, local_cfg.resolve()
    root_cfg = repo_root / "hobglobin.toml"
    if root_cfg.is_file():
        return [argv[0], "--config", str(root_cfg), *argv[1:]], root_cfg.resolve()
    pilot_cfg = repo_root / PILOT_CONFIG_NAME
    if pilot_cfg.is_file():
        return [argv[0], "--config", str(pilot_cfg), *argv[1:]], pilot_cfg.resolve()
    return argv, None


def extract_report_summary(
    config_path: Path | None, started_at: float
) -> dict[str, Any]:
    """Read structured counts from .hobglobin/logs/last-report.json if freshly updated."""
    if config_path is None:
        return {}
    report_path = config_path.parent / ".hobglobin" / "logs" / "last-report.json"
    if not report_path.is_file():
        return {}
    try:
        if report_path.stat().st_mtime + 1.0 < started_at:
            return {}
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    keys = (
        "status",
        "passed",
        "cached",
        "failed",
        "timeout",
        "blocked",
        "skipped",
        "duration_ms",
    )
    return {k: data[k] for k in keys if k in data}


def extract_shadow_summary(stdout_text: str, is_json: bool) -> dict[str, Any]:
    """Extract shadow-mode missed_regressions and policy_safe from stdout."""
    if not stdout_text.strip():
        return {}
    if is_json:
        for line in stdout_text.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "policy_safe" in obj and "missed_regressions" in obj:
                keys = (
                    "predicted_checks",
                    "actual_checks",
                    "predicted_failures",
                    "actual_failures",
                    "missed_regressions",
                    "policy_safe",
                )
                return {k: obj[k] for k in keys if k in obj}
        return {}
    m_missed = _SHADOW_MISSED_RE.search(stdout_text)
    if not m_missed:
        return {}
    missed = int(m_missed.group(1))
    m_verdict = _SHADOW_VERDICT_RE.search(stdout_text)
    safe = (m_verdict.group(1) == "SAFE") if m_verdict else (missed == 0)
    return {"missed_regressions": missed, "policy_safe": safe}


def detect_flags(argv: list[str]) -> list[str]:
    return [tok for tok in argv[1:] if tok.startswith("-")]


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, separators=(",", ":")) + "\n")


def generate_pilot_configs() -> list[Path]:
    """Generate per-repo isolated root configs excluded via local `.git/info/exclude`."""
    if LEGACY_CONFIGS_DIR.exists():
        shutil.rmtree(LEGACY_CONFIGS_DIR, ignore_errors=True)
    written: list[Path] = []

    # 1. agentic-workspace (root = WORKSPACE_ROOT -> isolated WORKSPACE_ROOT/.hobglobin/)
    ws_ruff = WORKSPACE_ROOT / ".venv" / "Scripts" / "ruff.exe"
    ws_mypy = WORKSPACE_ROOT / ".venv" / "Scripts" / "mypy.exe"
    py = Path(sys.executable).resolve()
    if ws_ruff.is_file() and ws_mypy.is_file():
        ensure_git_info_exclude(WORKSPACE_ROOT, [PILOT_CONFIG_NAME, ".hobglobin/"])
        ws_cfg = WORKSPACE_ROOT / PILOT_CONFIG_NAME
        ws_cfg.write_text(
            f"""[project]
name = "agentic-workspace"

[execution]
timeout = 120
max_parallel = 4

[checks.ruff_check]
command = ["{str(ws_ruff).replace(chr(92), "/")}", "check", "--isolated", "scripts", "tests"]

[checks.ruff_format]
command = ["{str(ws_ruff).replace(chr(92), "/")}", "format", "--isolated", "--check", "scripts", "tests"]

[checks.mypy_scripts]
command = ["{str(ws_mypy).replace(chr(92), "/")}", "--check-untyped-defs", "scripts"]

[checks.health]
command = ["{str(py).replace(chr(92), "/")}", "-B", "scripts/health_check.py"]
""",
            encoding="utf-8",
            newline="\n",
        )
        written.append(ws_cfg)

    # 2. osrs-market-suite (root = repo/osrs-market-suite -> isolated repo/osrs-market-suite/.hobglobin/)
    osrs_root = WORKSPACE_ROOT / "repo" / "osrs-market-suite"
    market = osrs_root / "market"
    osrs_ruff = market / ".venv" / "Scripts" / "ruff.exe"
    osrs_mypy = market / ".venv" / "Scripts" / "mypy.exe"
    osrs_py = market / ".venv" / "Scripts" / "python.exe"
    node = shutil.which("node")
    if osrs_ruff.is_file() and osrs_mypy.is_file() and osrs_py.is_file() and node:
        ensure_git_info_exclude(osrs_root, [PILOT_CONFIG_NAME, ".hobglobin/"])
        osrs_cfg = osrs_root / PILOT_CONFIG_NAME
        osrs_cfg.write_text(
            f"""[project]
name = "osrs-market-suite"

[execution]
timeout = 120
max_parallel = 4

[checks.ruff_format]
command = ["{str(osrs_ruff).replace(chr(92), "/")}", "format", "--check", "."]
cwd = "market"

[checks.ruff_check]
command = ["{str(osrs_ruff).replace(chr(92), "/")}", "check", "."]
cwd = "market"

[checks.mypy]
command = ["{str(osrs_mypy).replace(chr(92), "/")}", "wiki.py", "app.py", "catalogue.py", "store.py", "portfolio.py", "portfolio_store.py"]
cwd = "market"

[checks.unittest]
command = ["{str(osrs_py).replace(chr(92), "/")}", "-B", "-m", "unittest", "-v"]
cwd = "market"

[checks.node_test]
command = ["{node.replace(chr(92), "/")}", "--test", "test_market_js.mjs", "test_portfolio_js.mjs"]
cwd = "market"
""",
            encoding="utf-8",
            newline="\n",
        )
        written.append(osrs_cfg)

    return written


def install_pilot(bin_dir: Path | None = None) -> int:
    folder = (bin_dir or default_bin_dir()).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    native_exe = native_binary_path(folder)

    env = env_with_blood()
    blood_bin = shutil.which("blood", path=env.get("PATH", ""))
    if not blood_bin:
        print("error: 'blood' compiler not found on PATH", file=sys.stderr)
        return 1

    print(f"Building native Hobglobin -> {native_exe}")
    res = subprocess.run(
        [blood_bin, "build", "hobglobin.main", "-o", str(native_exe)],
        cwd=str(HOBGLOBIN_REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0 or not native_exe.is_file():
        print(
            f"error: blood build failed:\n{res.stdout}\n{res.stderr}", file=sys.stderr
        )
        return 1

    entry = str(Path(__file__).resolve())
    py = str(Path(sys.executable).resolve())

    if os.name == "nt":
        escaped = entry.replace("'", "'\"'\"'")
        (folder / "hobglobin").write_text(
            "#!/usr/bin/env sh\n"
            f"entry='{escaped}'\n"
            "if command -v wslpath >/dev/null 2>&1; then\n"
            '  entry=$(wslpath -u "$entry")\n'
            '  exec python3 -B -X utf8 "$entry" "$@"\n'
            "fi\n"
            'exec python -B -X utf8 "$entry" "$@"\n',
            encoding="utf-8",
            newline="\n",
        )
        (folder / "hobglobin.cmd").write_text(
            "@echo off\r\n@setlocal DisableDelayedExpansion\r\n"
            f'@"{py}" -B -X utf8 "{entry}" %*\r\n',
            encoding="utf-8",
            newline="",
        )
        (folder / "hobglobin.ps1").write_text(
            "& '"
            + py.replace("'", "''")
            + "' -B -X utf8 '"
            + entry.replace("'", "''")
            + "' @args\nexit $LASTEXITCODE\n",
            encoding="utf-8",
            newline="\n",
        )
    else:
        launcher = folder / "hobglobin"
        launcher.write_text(
            f'#!/usr/bin/env sh\nexec "{py}" -B -X utf8 "{entry}" "$@"\n',
            encoding="utf-8",
            newline="\n",
        )
        launcher.chmod(0o755)

    cfgs = generate_pilot_configs()
    print(f"Installed hobglobin launchers in {folder}")
    print(
        f"Generated {len(cfgs)} isolated root pilot configs: {[str(c) for c in cfgs]}"
    )
    return 0


def log_task(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="hobglobin --pilot-log-task")
    parser.add_argument("--repo", required=True, help="Repository name")
    parser.add_argument("--task-id", required=True, help="Short task identifier")
    parser.add_argument("--native-match", choices=["yes", "no"], required=True)
    parser.add_argument(
        "--calls", type=int, default=1, help="Verification calls in task"
    )
    parser.add_argument("--retries", type=int, default=0, help="Repair retries in task")
    parser.add_argument("--useful", type=int, choices=[1, 2, 3, 4, 5], default=4)
    parser.add_argument(
        "--note", default="", help="One-line friction or usefulness note"
    )
    ns = parser.parse_args(argv)
    rec = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "repo": ns.repo,
        "task_id": ns.task_id,
        "native_match": ns.native_match == "yes",
        "calls": ns.calls,
        "retries": ns.retries,
        "useful": ns.useful,
        "note": ns.note,
    }
    append_jsonl(TASKS_LOG, rec)
    print(f"Logged T5 task '{ns.task_id}' ({ns.repo}) -> {TASKS_LOG}")
    return 0


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def print_report() -> int:
    invs = load_jsonl(INVOCATIONS_LOG)
    tasks = load_jsonl(TASKS_LOG)

    print(
        f"Hobglobin T5 Pilot Summary ({len(invs)} invocations, {len(tasks)}/30 tasks)"
    )
    if tasks:
        ckpt = (len(tasks) // 10) * 10
        mismatches = sum(1 for t in tasks if not t.get("native_match", True))
        avg_useful = round(statistics.mean(t.get("useful", 0) for t in tasks), 2)
        print(
            f"  Checkpoints reached: {ckpt}/30 | Native mismatches: {mismatches} | Avg usefulness: {avg_useful}/5"
        )

    by_repo: dict[str, list[dict[str, Any]]] = {}
    for inv in invs:
        by_repo.setdefault(str(inv.get("repo", "unknown")), []).append(inv)
    for repo, rows in sorted(by_repo.items()):
        med_ms = round(statistics.median(r.get("wall_ms", 0.0) for r in rows), 1)
        tot_bytes = sum(int(r.get("stdout_bytes", 0)) for r in rows)
        tot_tok = sum(int(r.get("stdout_tokens_est", 0)) for r in rows)
        cached_sum = sum(int(r.get("report", {}).get("cached", 0)) for r in rows)
        shadow_rows = [r["shadow"] for r in rows if "shadow" in r]
        shadow_missed = sum(int(s.get("missed_regressions", 0)) for s in shadow_rows)
        shadow_str = (
            f" | shadow={len(shadow_rows)} (missed={shadow_missed})"
            if shadow_rows
            else ""
        )
        print(
            f"  {repo:20s}: {len(rows):3d} runs | median={med_ms:7.1f}ms | "
            f"stdout={tot_tok:5d} tok ({tot_bytes:6d} B) | cached={cached_sum}{shadow_str}"
        )
    return 0


def run_wrapped(
    argv: list[str], bin_dir: Path | None = None, log_path: Path | None = None
) -> int:
    native_exe = native_binary_path(bin_dir)
    if not native_exe.is_file():
        print(
            f"error: native hobglobin binary not found at {native_exe}. "
            "Run 'python scripts/hobglobin_pilot.py --pilot-install' first.",
            file=sys.stderr,
        )
        return 2

    cwd = Path.cwd()
    repo_root = detect_repo_root(cwd)
    effective_argv, cfg_path = resolve_pilot_config(cwd, repo_root, argv)

    started_wall = time.time()
    t0 = time.perf_counter_ns()
    proc = subprocess.run(
        [str(native_exe), *effective_argv],
        cwd=str(cwd),
        env=env_with_blood(),
        capture_output=True,
        check=False,
    )
    elapsed_ms = round((time.perf_counter_ns() - t0) / 1_000_000.0, 2)

    if proc.stdout:
        sys.stdout.buffer.write(proc.stdout)
        sys.stdout.buffer.flush()
    if proc.stderr:
        sys.stderr.buffer.write(proc.stderr)
        sys.stderr.buffer.flush()

    subcmd = effective_argv[0] if effective_argv else ""
    flags = detect_flags(effective_argv)
    stdout_text = proc.stdout.decode("utf-8", errors="replace")
    stderr_text = proc.stderr.decode("utf-8", errors="replace")
    report_summary = (
        extract_report_summary(cfg_path, started_wall) if subcmd == "check" else {}
    )
    shadow_summary = (
        extract_shadow_summary(stdout_text, "--json" in flags)
        if subcmd == "check" and "--shadow" in flags
        else {}
    )

    record: dict[str, Any] = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "repo": repo_root.name,
        "subcommand": subcmd,
        "flags": flags,
        "exit_code": proc.returncode,
        "wall_ms": elapsed_ms,
        "stdout_bytes": len(proc.stdout),
        "stderr_bytes": len(proc.stderr),
        "stdout_tokens_est": estimate_tokens(stdout_text),
        "stderr_tokens_est": estimate_tokens(stderr_text),
        "task_id": detect_task_id(repo_root),
    }
    if report_summary:
        record["report"] = report_summary
    if shadow_summary:
        record["shadow"] = shadow_summary

    try:
        append_jsonl(log_path or INVOCATIONS_LOG, record)
    except OSError:
        pass
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--pilot-install":
        return install_pilot()
    if args and args[0] == "--pilot-log-task":
        return log_task(args[1:])
    if args and args[0] == "--pilot-report":
        return print_report()
    return run_wrapped(args)


if __name__ == "__main__":
    raise SystemExit(main())
