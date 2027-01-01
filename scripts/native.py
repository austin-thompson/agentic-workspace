"""Explicit native checks for trusted local checkouts. Never evaluate repository metadata."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from ws_io import require_safe_path, require_schema_v1

ACTIONS = ("lint", "types", "test")
TOKENS = {"$PYTHON": lambda: sys.executable}
ALLOWED_SPEC_KEYS = frozenset({"cwd", "venv", *ACTIONS})


def _validate_command_list(action: str, commands: object) -> list[list[str]]:
    if not isinstance(commands, list):
        raise TypeError(f"Invalid {action} check configuration: expected a list")
    validated: list[list[str]] = []
    for cmd in commands:
        if (
            not isinstance(cmd, list)
            or not cmd
            or not all(isinstance(part, str) and part.strip() for part in cmd)
        ):
            raise ValueError(
                f"Invalid {action} check command: expected non-empty list of strings"
            )
        validated.append(cmd)
    return validated


def validate_checks_config(projects: object) -> list[str]:
    """Validate config/checks.json project entries without executing commands."""
    errors: list[str] = []
    if not isinstance(projects, dict) or not projects:
        return ["config/checks.json requires a non-empty 'projects' object"]
    for proj_id, specs in sorted(projects.items()):
        if not isinstance(proj_id, str) or not proj_id.strip():
            errors.append(f"Invalid project key in config/checks.json: {proj_id!r}")
            continue
        if not isinstance(specs, dict):
            errors.append(f"Project {proj_id!r} checks spec must be an object")
            continue
        extra = sorted(set(specs) - ALLOWED_SPEC_KEYS)
        if extra:
            errors.append(
                f"Project {proj_id!r} has unknown checks key(s): {', '.join(extra)}"
            )
        sub = specs.get("cwd")
        if sub is not None and (
            not isinstance(sub, str)
            or not sub.strip()
            or Path(sub).is_absolute()
            or ".." in Path(sub).parts
        ):
            errors.append(f"Project {proj_id!r} has unsafe cwd: {sub!r}")
        for action in ACTIONS:
            if action not in specs:
                errors.append(f"Project {proj_id!r} missing required {action!r} suite")
                continue
            try:
                cmds = _validate_command_list(action, specs[action])
            except (TypeError, ValueError) as exc:
                errors.append(f"Project {proj_id!r}: {exc}")
                continue
            if not cmds:
                errors.append(
                    f"Project {proj_id!r} required {action!r} suite contains no commands"
                )
    return errors


def load_checks(root: Path) -> dict[str, Any]:
    path = root / "config/checks.json"
    if not path.is_file():
        return {}
    require_safe_path(path, "Unsafe checks configuration")
    data = require_schema_v1(
        json.loads(path.read_text(encoding="utf8")),
        "Invalid checks schema",
        required_field="projects",
        field_type=dict,
    )
    return data["projects"]


def expand(cmd: list[str]) -> list[str]:
    return [TOKENS[part]() if part in TOKENS else part for part in cmd]


def execute(cwd: Path, cmd: list[str], verbose: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {"command": [Path(cmd[0]).name, *cmd[1:]], "code": None}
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


def resolve_tool(cmd: list[str], cwd: Path, use_venv: bool) -> list[str]:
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


def native(
    root: Path,
    context: dict[str, Any],
    action: str,
    project: str | None = None,
    verbose: bool = False,
    checks_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if project is None:
        if context["kind"] == "workspace":
            project = "."
        elif context["kind"] == "registered":
            project = context["project"].split("/")[1]
        else:
            raise ValueError("Choose a registered target with --project ID")
    if project != "." and "repo/" + project not in context["projects"]:
        raise ValueError("Unregistered project")
    report: dict[str, Any] = {"target": project, "checks": [], "executed_count": 0}
    catalog = {**load_checks(root), **(checks_override or {})}
    if project not in catalog:
        return dict(report, status="unsupported", code=2)
    specs = catalog[project]
    if not isinstance(specs, dict):
        raise TypeError("Invalid checks project specification")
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
    requested_actions = ACTIONS if action == "check" else (action,)
    planned: list[tuple[str, list[str]]] = []
    for name in requested_actions:
        if name not in specs:
            report["checks"].append(
                {
                    "check": name,
                    "command": [],
                    "code": 2,
                    "status": "failed",
                    "error": f"Required {name} suite is not configured",
                }
            )
            return dict(report, code=2, status="failed")
        commands = _validate_command_list(name, specs[name])
        if not commands:
            report["checks"].append(
                {
                    "check": name,
                    "command": [],
                    "code": 2,
                    "status": "failed",
                    "error": f"Required {name} suite contains no commands",
                }
            )
            return dict(report, code=2, status="failed")
        for raw in commands:
            planned.append((name, raw))
    for name, raw in planned:
        cmd = resolve_tool(expand(raw), cwd, use_venv)
        entry = execute(cwd, cmd, verbose=verbose)
        report["checks"].append(dict(entry, check=name))
        report["executed_count"] += 1
        if entry["status"] != "passed":
            return dict(report, code=entry["code"] or 127, status=entry["status"])
    return dict(report, code=0, status="passed")
