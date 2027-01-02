"""Translate workspace config/checks.json entries into Hobglobin TOML.

Keeps config/checks.json as the single source of truth for workspace verification
requirements so native Python and Hobglobin execute identical checks (DEC-005).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from native import ACTIONS, expand, load_checks, resolve_tool

_SAFE_KEY_RE = re.compile(r"[^a-z0-9]+")


def _slug(text: str) -> str:
    stem = Path(text).stem.lower()
    cleaned = _SAFE_KEY_RE.sub("_", stem).strip("_")
    return cleaned or "cmd"


def _toml_str(value: str) -> str:
    """Encode a string as a valid TOML basic string using JSON escaping."""
    return json.dumps(value)


def _toml_str_array(items: list[str]) -> str:
    return "[" + ", ".join(_toml_str(item) for item in items) + "]"


def _normalize_cmd_paths(cmd: list[str]) -> list[str]:
    if not cmd:
        return cmd
    first = cmd[0].replace("\\", "/")
    return [first, *cmd[1:]]


def build_hobglobin_checks(
    root: Path,
    project: str,
    actions: tuple[str, ...] = ACTIONS,
    catalog: dict[str, Any] | None = None,
    absolute_cwd: bool = False,
) -> tuple[str, Path, list[dict[str, Any]]]:
    """Resolve config/checks.json commands into deterministic Hobglobin check specs."""
    checks_catalog = load_checks(root) if catalog is None else catalog
    if project not in checks_catalog:
        raise KeyError(f"Unknown project {project!r} in config/checks.json")
    specs = checks_catalog[project]
    if not isinstance(specs, dict):
        raise TypeError(f"Invalid checks spec for project {project!r}")

    base = root if project == "." else root / "repo" / project
    sub = specs.get("cwd")
    rel_cwd = ""
    if sub:
        if (
            not isinstance(sub, str)
            or not sub.strip()
            or Path(sub).is_absolute()
            or ".." in Path(sub).parts
        ):
            raise ValueError(f"Unsafe cwd {sub!r} for project {project!r}")
        cwd = base / sub
        rel_cwd = sub.replace("\\", "/")
    else:
        cwd = base
    effective_cwd = str(cwd.resolve()).replace("\\", "/") if absolute_cwd else rel_cwd

    use_venv = bool(specs.get("venv"))
    project_name = root.name if project == "." else project
    planned: list[dict[str, Any]] = []

    for action in actions:
        if action not in specs:
            raise ValueError(f"Project {project!r} missing required {action!r} suite")
        raw_commands = specs[action]
        if not isinstance(raw_commands, list) or not raw_commands:
            raise ValueError(
                f"Project {project!r} {action!r} suite must be a non-empty list"
            )
        for idx, raw in enumerate(raw_commands, start=1):
            if (
                not isinstance(raw, list)
                or not raw
                or not all(isinstance(part, str) and part.strip() for part in raw)
            ):
                raise ValueError(f"Invalid command in {project!r}.{action}[{idx}]")
            resolved = _normalize_cmd_paths(resolve_tool(expand(raw), cwd, use_venv))
            check_name = f"{action}_{idx:02d}_{_slug(resolved[0])}"
            planned.append(
                {
                    "name": check_name,
                    "action": action,
                    "command": resolved,
                    "cwd": effective_cwd,
                }
            )

    return project_name, base, planned


def render_hobglobin_toml(
    root: Path,
    project: str,
    actions: tuple[str, ...] = ACTIONS,
    timeout: int = 120,
    max_parallel: int = 4,
    catalog: dict[str, Any] | None = None,
    absolute_cwd: bool = False,
) -> str:
    """Render a deterministic Hobglobin TOML configuration from config/checks.json."""
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    if max_parallel <= 0:
        raise ValueError("max_parallel must be positive")

    project_name, _, checks = build_hobglobin_checks(
        root, project, actions=actions, catalog=catalog, absolute_cwd=absolute_cwd
    )
    lines: list[str] = [
        "# Generated from config/checks.json by scripts/hobglobin_config.py (DEC-005).",
        "[project]",
        f"name = {_toml_str(project_name)}",
        "",
        "[execution]",
        f"timeout = {timeout}",
        f"max_parallel = {max_parallel}",
    ]
    for chk in checks:
        lines.extend(
            [
                "",
                f"[checks.{chk['name']}]",
                f"command = {_toml_str_array(chk['command'])}",
            ]
        )
        if chk["cwd"]:
            lines.append(f"cwd = {_toml_str(chk['cwd'])}")
    return "\n".join(lines) + "\n"
