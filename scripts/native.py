"""Explicit native checks for trusted local checkouts. Never evaluate repository metadata."""
import os
import subprocess
import sys
from pathlib import Path

BASH = os.environ.get("WORKSPACE_BASH", "bash")
CHECKS = {
    ".": {
        "lint": [["ruff", "check", "--isolated", "scripts/task_state.py"], ["shellcheck", "scripts/ws"]],
        "types": [["mypy", "--check-untyped-defs", "scripts/task_state.py"]],
        "test": [[BASH, "scripts/verify.sh", "full"]],
    },
    "agentdash": {
        "lint": [["go", "vet", "./..."]],
        "types": [["go", "build", "./..."]],
        "test": [["go", "test", "./..."]],
    },
    "switchboard": {
        "lint": [["cargo", "fmt", "--check"], ["cargo", "clippy", "--locked", "--all-targets", "--", "-D", "warnings"]],
        "types": [["cargo", "check", "--locked", "--all-targets"]],
        "test": [["cargo", "test", "--locked"], [sys.executable, "-B", "src/test_bridge.py"]],
    },
    "osrs-market-suite": {
        "lint": [["ruff", "format", "--check", "."], ["ruff", "check", "."]],
        "types": [["mypy", "wiki.py"]],
        "test": [[sys.executable, "-m", "unittest"]],
    },
}


def execute(cwd, cmd):
    result = {"command": [Path(cmd[0]).name, *cmd[1:]], "code": None}
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False)
    except OSError:
        return dict(result, status="unavailable")
    return dict(result, code=proc.returncode, status="failed" if proc.returncode else "passed")


def native(root, context, action, project=None):
    if project is None:
        if context["kind"] == "workspace":
            project = "."
        elif context["kind"] == "registered":
            project = context["project"].split("/")[1]
        else:
            raise ValueError("Choose a registered target with --project ID")
    if project != "." and "repo/" + project not in context["projects"]:
        raise ValueError("Unregistered project")
    report = {"target": project, "checks": []}
    if project not in CHECKS:
        return dict(report, status="unsupported", code=2)
    base = root if project == "." else root / "repo" / project
    cwd = base / "market" if project == "osrs-market-suite" else base
    if cwd.resolve() != cwd or not cwd.is_dir() or not (base / ".git").exists():
        return dict(report, status="unavailable", code=1)
    specs = CHECKS[project]
    for name in (specs if action == "check" else [action]):
        for cmd in specs[name]:
            if project == "osrs-market-suite" and (cwd / ".venv").is_dir() and cmd[0] != "mypy":
                folder = cwd / ".venv" / ("Scripts" if os.name == "nt" else "bin")
                tool = "python" if cmd[0] == sys.executable else cmd[0]
                cmd = [str(folder / (tool + (".exe" if os.name == "nt" else ""))), *cmd[1:]]
            entry = execute(cwd, cmd)
            report["checks"].append(dict(entry, check=name))
            if entry["status"] != "passed":
                return dict(report, code=entry["code"] or 127, status=entry["status"])
    return dict(report, code=0, status="passed")
