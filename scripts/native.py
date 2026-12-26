"""Explicit native checks for trusted local checkouts. Never evaluate repository metadata."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASH = os.environ.get("WORKSPACE_BASH", "bash")
ACTIONS = ("lint", "types", "test")
TOKENS = {"$BASH": lambda: BASH, "$PYTHON": lambda: sys.executable}


def load_checks(root):
    path = root / "config/checks.json"
    if not path.is_file():
        return {}
    if path.resolve() != path:
        raise ValueError("Unsafe checks configuration")
    data = json.loads(path.read_text(encoding="utf8"))
    if (
        not isinstance(data, dict)
        or type(data.get("schema")) is not int
        or data["schema"] != 1
        or not isinstance(data.get("projects"), dict)
    ):
        raise ValueError("Invalid checks schema")
    return data["projects"]


def expand(cmd):
    return [TOKENS[part]() if part in TOKENS else part for part in cmd]


def execute(cwd, cmd, verbose=False):
    result = {"command": [Path(cmd[0]).name, *cmd[1:]], "code": None}
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False)
    except OSError:
        return dict(result, status="unavailable")
    if verbose and proc.returncode:
        for stream in (proc.stdout, proc.stderr):
            if stream:
                sys.stderr.write(stream.decode(errors="replace"))
    return dict(
        result, code=proc.returncode, status="failed" if proc.returncode else "passed"
    )


def resolve_tool(cmd, cwd, use_venv):
    """Prefer project .venv executables when present, and fall back to ~/.cargo/bin for cargo."""
    exe = cmd[0]
    suffix = ".exe" if os.name == "nt" else ""
    if use_venv and (cwd / ".venv").is_dir():
        folder = cwd / ".venv" / ("Scripts" if os.name == "nt" else "bin")
        tool = "python" if exe == sys.executable else exe
        candidate = folder / (tool + ("" if tool.endswith(suffix) else suffix))
        if candidate.is_file():
            return [str(candidate), *cmd[1:]]
    if exe == "cargo" and shutil.which("cargo") is None:
        cargo_bin = Path.home() / ".cargo" / "bin" / ("cargo" + suffix)
        if cargo_bin.is_file():
            return [str(cargo_bin), *cmd[1:]]
    return cmd


def native(root, context, action, project=None, verbose=False, checks_override=None):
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
    catalog = {**load_checks(root), **(checks_override or {})}
    if project not in catalog:
        return dict(report, status="unsupported", code=2)
    specs = catalog[project]
    base = root if project == "." else root / "repo" / project
    sub = specs.get("cwd")
    if sub:
        if (
            not isinstance(sub, str)
            or Path(sub).is_absolute()
            or ".." in Path(sub).parts
        ):
            raise ValueError("Unsafe check working directory")
        cwd = base / sub
    else:
        cwd = base
    if cwd.resolve() != cwd or not cwd.is_dir() or not (base / ".git").exists():
        return dict(report, status="unavailable", code=1)
    use_venv = bool(specs.get("venv"))
    for name in ACTIONS if action == "check" else (action,):
        for raw in specs.get(name, []):
            cmd = resolve_tool(expand(raw), cwd, use_venv)
            entry = execute(cwd, cmd, verbose=verbose)
            report["checks"].append(dict(entry, check=name))
            if entry["status"] != "passed":
                return dict(report, code=entry["code"] or 127, status=entry["status"])
    return dict(report, code=0, status="passed")
