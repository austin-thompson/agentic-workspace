"""Shared Git subprocess, atomic JSON write, path safety and schema helpers."""

import json
import os
import re
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Literal, overload

PERSONAL_PATH_RE = re.compile(
    r"(?:[A-Za-z]:[/\\]Users[/\\][^/\\\s<>`\"']+)"
    r"|(?:(?<![A-Za-z0-9_])/(?:Users|home)/[^/\s<>`\"']+)"
)


def normalize_rel_path(rel_posix: str) -> str:
    """Normalize slashes and strip leading './' segments without corrupting dotfiles."""
    norm = rel_posix.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def find_personal_path(text: str) -> str | None:
    """Return the first non-placeholder personal absolute path in text, if any."""
    for match in PERSONAL_PATH_RE.finditer(text):
        found = match.group(0)
        if "<" in found or "$" in found or "%" in found:
            continue
        return found
    return None


@overload
def git_run(
    cwd: Path,
    *args: str,
    env: Mapping[str, str] | None = None,
    no_optional_locks: bool = True,
    text: Literal[True] = True,
    check: bool = False,
) -> subprocess.CompletedProcess[str]: ...


@overload
def git_run(
    cwd: Path,
    *args: str,
    env: Mapping[str, str] | None = None,
    no_optional_locks: bool = True,
    text: Literal[False],
    check: bool = False,
) -> subprocess.CompletedProcess[bytes]: ...


def git_run(
    cwd: Path,
    *args: str,
    env: Mapping[str, str] | None = None,
    no_optional_locks: bool = True,
    text: bool = True,
    check: bool = False,
) -> subprocess.CompletedProcess[Any]:
    """Run a Git command with consistent UTF-8 decoding and optional lock suppression."""
    cmd = ["git", *(["--no-optional-locks"] if no_optional_locks else []), *args]
    if text:
        return subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf8",
            errors="replace",
            check=check,
        )
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        check=check,
    )


def git_ok(
    cwd: Path,
    *args: str,
    env: Mapping[str, str] | None = None,
    no_optional_locks: bool = True,
) -> str:
    """Run a Git command and return stripped stdout, raising RuntimeError on failure."""
    proc = git_run(
        cwd, *args, env=env, no_optional_locks=no_optional_locks, text=True, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr or proc.stdout}")
    return proc.stdout.strip()


def atomic_write_json(
    path: Path,
    payload: Any,
    *,
    before_replace: Callable[[], None] | None = None,
    on_replace_error: Callable[[], None] | None = None,
) -> None:
    """Write JSON atomically via temp file + fsync + replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
    try:
        with tmp.open("w", encoding="utf8") as fh:
            json.dump(payload, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        if before_replace is not None:
            before_replace()
        try:
            tmp.replace(path)
        except OSError:
            if on_replace_error is not None:
                on_replace_error()
            raise
    finally:
        tmp.unlink(missing_ok=True)


def require_safe_path(path: Path, message: str = "Unsafe path") -> Path:
    """Reject symlinks and paths whose resolved location differs from the given path."""
    if path.is_symlink() or path.resolve() != path:
        raise ValueError(message)
    return path


def require_schema_v1(
    raw: object,
    message: str = "Invalid schema",
    *,
    expected_schema: int = 1,
    required_field: str | None = None,
    field_type: type | None = None,
    field_message: str | None = None,
) -> dict[str, Any]:
    """Validate a schema-versioned JSON object and optional top-level typed field."""
    if (
        not isinstance(raw, dict)
        or type(raw.get("schema")) is not int
        or raw["schema"] != expected_schema
    ):
        raise ValueError(message)
    if (
        required_field is not None
        and field_type is not None
        and not isinstance(raw.get(required_field), field_type)
    ):
        raise ValueError(field_message or message)
    return raw
