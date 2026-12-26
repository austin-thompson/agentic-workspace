"""Workspace-only impact estimates. Dynamic edges remain unknown."""

import ast
import os
import subprocess
import sys
from pathlib import Path

from native import execute


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE)


def changes(root, base=None):
    files: set[str] = set()
    commands = [
        ["diff", "--cached"],
        ["diff"],
        ["ls-files", "--others", "--exclude-standard"],
    ]
    if base:
        if len(base) != 40 or any(c not in "0123456789abcdef" for c in base):
            raise ValueError("Expected full base SHA")
        merge = git(root, "merge-base", "--all", base, "HEAD").splitlines()
        if len(merge) != 1:
            raise ValueError("Ambiguous merge base")
        commands.append(["diff", merge[0].decode("ascii"), "HEAD"])
    for cmd in commands:
        if cmd[0] == "diff":
            cmd.extend(["--no-renames", "--name-only", "--no-ext-diff"])
        files.update(
            os.fsdecode(name)
            for name in git(root, *cmd, "-z", "--").split(b"\0")
            if name
        )
    hidden = {
        "private",
        "scratch",
        "repo",
        "worktrees",
        "local",
        "generated",
        "build",
        "dist",
    }
    return sorted(
        {
            name if not hidden.intersection(name.split("/")) else "<excluded>"
            for name in files
        }
    )


def graph(root):
    result: dict[str, set[str]] = {}
    for folder in ("scripts", "tests/integration"):
        for path in sorted((root / folder).glob("*.py")):
            if path.resolve() != path:
                raise ValueError("Unexpected source link")
            key = path.relative_to(root).as_posix()
            imports = result[key] = set()
            for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
                if isinstance(node, ast.Import):
                    imports.update(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module)
    return {
        key: sorted(other for other in result if Path(other).stem in names)
        for key, names in result.items()
    }


def consumers(edges, files):
    seen = set(files)
    while new := {key for key, deps in edges.items() if seen.intersection(deps)} - seen:
        seen.update(new)
    return sorted(seen - set(files))


def inspect(root, action, arg=None):
    checks: list[dict[str, object]] = []
    report: dict[str, object] = {
        "target": ".",
        "inferred": True,
        "checks": checks,
        "code": 0,
    }
    try:
        edges = graph(root)
        if action == "map":
            report["imports"] = {k: v for k, v in edges.items() if not arg or arg in k}
            if not report["imports"]:
                raise ValueError("No matching modules")
            return report
        paths = changes(root, arg)
        report.update(files=paths, consumers=consumers(edges, paths))
    except (SyntaxError, OSError, ValueError, subprocess.CalledProcessError) as error:
        if action == "map":
            raise ValueError("Map discovery failed") from error
        paths = []
        report.update(
            files=[],
            consumers=[],
            uncertainty="Discovery failed or baseline unavailable",
        )
    selection = ["full"]
    report["selection"] = selection
    report["reason"] = "Static imports omit dynamic calls and subprocesses"
    if paths == ["scripts/task_state.py"] and (root / paths[0]).is_file():
        selection.insert(0, "phase probe")
    if action == "impact":
        return report
    for name in selection:
        cmd = (
            [sys.executable, "-B", "tests/integration/verify.py", "full"]
            if name == "full"
            else [sys.executable, "-B", "tests/phase_probe.py", paths[0]]
        )
        result = execute(root, cmd)
        checks.append(result)
        if result["status"] != "passed":
            report["code"] = result["code"] or 127
            break
    return report
