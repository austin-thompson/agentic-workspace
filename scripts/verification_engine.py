"""User-selectable verification engine dispatch (`native`, `hobglobin`, `shadow`).

Implements DEC-005: native Python remains the default baseline; Hobglobin is an
optional accelerator consuming the same config/checks.json requirements; shadow
mode runs both engines and surfaces any discrepancy explicitly.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from hobglobin_config import build_hobglobin_checks, render_hobglobin_toml
from native import ACTIONS, load_checks, native

ENGINES = ("native", "hobglobin", "shadow")


def parse_engine_args(args: list[str]) -> tuple[str | None, str]:
    """Parse optional `--project ID` and `--engine MODE` flags for check commands."""
    project: str | None = None
    engine = "native"
    seen_project = False
    seen_engine = False
    i = 1
    while i < len(args):
        tok = args[i]
        if tok == "--project" and not seen_project and i + 1 < len(args):
            project = args[i + 1]
            seen_project = True
            i += 2
        elif tok == "--engine" and not seen_engine and i + 1 < len(args):
            engine = args[i + 1]
            if engine not in ENGINES:
                raise ValueError(
                    f"Unknown verification engine {engine!r}; choose one of {', '.join(ENGINES)}"
                )
            seen_engine = True
            i += 2
        else:
            raise ValueError(f"Unsupported option {tok!r}")
    return project, engine


def find_hobglobin_binary(override: Path | str | None = None) -> Path | None:
    """Locate an installed Hobglobin executable without triggering compilation."""
    if override is not None:
        cand = Path(override)
        return cand if cand.is_file() else None
    env_bin = os.environ.get("HOBGLOBIN_BIN", "").strip()
    if env_bin:
        cand = Path(env_bin)
        return cand if cand.is_file() else None
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            native_exe = (
                Path(local_app) / "agentic-workspace" / "bin" / "hobglobin-native.exe"
            )
            if native_exe.is_file():
                return native_exe
    else:
        native_bin = Path.home() / ".local" / "bin" / "hobglobin-native"
        if native_bin.is_file():
            return native_bin
    found = shutil.which("hobglobin")
    return Path(found) if found else None


def _resolve_target_project(context: dict[str, Any], project: str | None) -> str:
    if project is None:
        if context["kind"] == "workspace":
            project = "."
        elif context["kind"] == "registered":
            project = context["project"].split("/")[1]
        else:
            raise ValueError("Choose a registered target with --project ID")
    if project != "." and "repo/" + project not in context["projects"]:
        raise ValueError("Unregistered project")
    return project


def _parse_first_json_line(text: str) -> dict[str, Any] | None:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("{"):
            continue
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def _emit_hobglobin_failures(report_data: dict[str, Any]) -> None:
    for chk in report_data.get("checks", []):
        if chk.get("status") == "passed":
            continue
        name = chk.get("name", "check")
        status = chk.get("status", "failed")
        sys.stderr.write(f"[hobglobin] {name}: {status}\n")
        for diag in chk.get("diagnostics", []):
            loc = (
                f"{diag.get('file', '')}:{diag.get('line', 0)}"
                if diag.get("file")
                else ""
            )
            code = f" [{diag['code']}]" if diag.get("code") else ""
            sys.stderr.write(f"  {loc}{code} {diag.get('message', '')}\n")
        if not chk.get("diagnostics") and chk.get("excerpt"):
            sys.stderr.write(str(chk["excerpt"]).rstrip() + "\n")
        if chk.get("error"):
            sys.stderr.write(f"  error: {chk['error']}\n")


def run_hobglobin(
    root: Path,
    context: dict[str, Any],
    action: str,
    project: str | None = None,
    verbose: bool = False,
    checks_override: dict[str, Any] | None = None,
    hobglobin_bin: Path | str | None = None,
) -> dict[str, Any]:
    """Execute workspace checks via Hobglobin using generated config/checks.json TOML."""
    target = _resolve_target_project(context, project)
    catalog = {**load_checks(root), **(checks_override or {})}
    if target not in catalog:
        return {
            "target": target,
            "engine": "hobglobin",
            "checks": [],
            "executed_count": 0,
            "status": "unsupported",
            "code": 2,
        }

    requested_actions = ACTIONS if action == "check" else (action,)
    _, base, planned = build_hobglobin_checks(
        root, target, actions=requested_actions, catalog=catalog, absolute_cwd=True
    )
    if not (base / ".git").exists() or not base.is_dir():
        return {
            "target": target,
            "engine": "hobglobin",
            "checks": [],
            "executed_count": 0,
            "status": "unavailable",
            "code": 1,
        }

    exe = find_hobglobin_binary(hobglobin_bin)
    if exe is None:
        return {
            "target": target,
            "engine": "hobglobin",
            "checks": [],
            "executed_count": 0,
            "status": "unavailable",
            "code": 2,
            "error": (
                "Hobglobin executable not found. Install via "
                "'python scripts/hobglobin_pilot.py --pilot-install' or pass --engine native."
            ),
        }

    toml_text = render_hobglobin_toml(
        root,
        target,
        actions=requested_actions,
        catalog=catalog,
        absolute_cwd=True,
    )
    planned_by_name = {item["name"]: item for item in planned}

    with tempfile.TemporaryDirectory(prefix="ws-hobglobin-") as tmp_dir:
        cfg_path = Path(tmp_dir) / "hobglobin.toml"
        cfg_path.write_text(toml_text, encoding="utf-8", newline="\n")
        try:
            proc = subprocess.run(
                [str(exe), "check", "--config", str(cfg_path), "--jobs", "4", "--json"],
                cwd=str(base),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except OSError as exc:
            return {
                "target": target,
                "engine": "hobglobin",
                "checks": [],
                "executed_count": 0,
                "status": "unavailable",
                "code": 2,
                "error": f"Failed to execute Hobglobin: {exc}",
            }

    parsed = _parse_first_json_line(proc.stdout)
    if parsed is None:
        if verbose and proc.stderr:
            sys.stderr.write(proc.stderr)
        return {
            "target": target,
            "engine": "hobglobin",
            "checks": [],
            "executed_count": 0,
            "status": "failed",
            "code": proc.returncode or 1,
            "error": "Hobglobin did not emit a valid JSON RunReport",
        }

    checks_out: list[dict[str, Any]] = []
    for rec in parsed.get("checks", []):
        name = str(rec.get("name", ""))
        spec = planned_by_name.get(name, {})
        cmd = spec.get("command", [str(rec.get("program", name))])
        checks_out.append(
            {
                "check": spec.get("action", action),
                "name": name,
                "command": [Path(cmd[0]).name, *cmd[1:]],
                "code": rec.get("exit_code", 0),
                "status": str(rec.get("status", "failed")),
            }
        )

    status = (
        "passed"
        if proc.returncode == 0 and parsed.get("status") == "passed"
        else "failed"
    )
    if verbose and status != "passed":
        _emit_hobglobin_failures(parsed)

    return {
        "target": target,
        "engine": "hobglobin",
        "checks": checks_out,
        "executed_count": len(checks_out),
        "status": status,
        "code": 0 if status == "passed" else (proc.returncode or 1),
        "duration_ms": parsed.get("duration_ms", 0),
    }


def run_shadow(
    root: Path,
    context: dict[str, Any],
    action: str,
    project: str | None = None,
    verbose: bool = False,
    checks_override: dict[str, Any] | None = None,
    hobglobin_bin: Path | str | None = None,
) -> dict[str, Any]:
    """Run both native Python and Hobglobin and surface any verdict discrepancy."""
    native_rep = native(
        root,
        context,
        action,
        project=project,
        verbose=verbose,
        checks_override=checks_override,
    )
    hob_rep = run_hobglobin(
        root,
        context,
        action,
        project=project,
        verbose=verbose,
        checks_override=checks_override,
        hobglobin_bin=hobglobin_bin,
    )
    shadow_match = native_rep["status"] == hob_rep["status"]
    both_passed = native_rep["status"] == "passed" and hob_rep["status"] == "passed"
    overall_status = "passed" if (both_passed and shadow_match) else "failed"
    overall_code = (
        0
        if overall_status == "passed"
        else (native_rep.get("code") or hob_rep.get("code") or 1)
    )
    if verbose and not shadow_match:
        sys.stderr.write(
            f"[shadow] engine discrepancy on {native_rep['target']} {action}: "
            f"native={native_rep['status']} hobglobin={hob_rep['status']}\n"
        )
    return {
        "target": native_rep["target"],
        "engine": "shadow",
        "checks": native_rep["checks"],
        "executed_count": native_rep.get("executed_count", 0),
        "status": overall_status,
        "code": overall_code,
        "shadow_match": shadow_match,
        "native_status": native_rep["status"],
        "hobglobin_status": hob_rep["status"],
        "hobglobin_checks": hob_rep["checks"],
    }


def run_verification(
    root: Path,
    context: dict[str, Any],
    action: str,
    project: str | None = None,
    engine: str = "native",
    verbose: bool = False,
    checks_override: dict[str, Any] | None = None,
    hobglobin_bin: Path | str | None = None,
) -> dict[str, Any]:
    """Execute workspace verification using the requested engine mode."""
    if engine not in ENGINES:
        raise ValueError(
            f"Unknown verification engine {engine!r}; choose one of {', '.join(ENGINES)}"
        )
    if engine == "native":
        rep = native(
            root,
            context,
            action,
            project=project,
            verbose=verbose,
            checks_override=checks_override,
        )
        return dict(rep, engine="native")
    if engine == "hobglobin":
        return run_hobglobin(
            root,
            context,
            action,
            project=project,
            verbose=verbose,
            checks_override=checks_override,
            hobglobin_bin=hobglobin_bin,
        )
    return run_shadow(
        root,
        context,
        action,
        project=project,
        verbose=verbose,
        checks_override=checks_override,
        hobglobin_bin=hobglobin_bin,
    )
