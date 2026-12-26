"""Phase 9.3 task lifecycle: verified evidence, stale handoff detection and gate preservation."""

import re
import subprocess
from pathlib import Path
from typing import Any

from task_state import (
    TASK_ID,
    Checkpoint,
    TaskId,
    fields,
    guidance,
    parse_checkpoint,
    resolve_task,
)

SHA40 = re.compile(r"[0-9a-f]{40}")


def evidence_from_results(
    results: list[dict[str, Any]],
    *,
    revision: str,
    repository: str = ".",
) -> dict[str, Any]:
    """Build a verified evidence summary strictly from passing check results."""
    if not SHA40.fullmatch(revision):
        raise ValueError("Evidence requires a full 40-character commit SHA.")
    if not results:
        raise ValueError("Cannot generate evidence from empty check results.")
    passed: list[str] = []
    for item in results:
        status = item.get("status")
        code = item.get("code")
        if status != "passed" or code != 0:
            label = item.get("check") or " ".join(item.get("command", [])) or "check"
            raise ValueError(
                f"Cannot generate verified evidence: {label} has status={status!r}, code={code!r}."
            )
        check_name = str(item.get("check") or "check")
        cmd = item.get("command")
        if isinstance(cmd, list) and cmd:
            passed.append(f"{check_name}({' '.join(str(x) for x in cmd)})")
        else:
            passed.append(check_name)
    line = f"Verified {repository}@{revision[:7]}: {', '.join(passed)} passed."
    return {
        "verified": True,
        "repository": repository,
        "revision": revision,
        "passed_checks": passed,
        "line": line,
    }


def _live_dirty_paths(repo: Path) -> list[str]:
    if not (repo / ".git").exists():
        return []
    proc = subprocess.run(
        ["git", "status", "--porcelain=v1", "-uall"],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf8",
        check=False,
    )
    if proc.returncode != 0:
        return []
    return [line[3:].strip() for line in proc.stdout.splitlines() if len(line) > 3]


def _load_checkpoint(root: Path, task: str) -> Checkpoint:
    state_path = root / "scratch/runs" / task / "state.json"
    if not state_path.is_file():
        return Checkpoint(
            schema=1, task=TaskId(task), stage="ready", failures=0, history=[]
        )
    import json

    raw = json.loads(state_path.read_text(encoding="utf8"))
    return parse_checkpoint(TaskId(task), raw)


def inspect_handoff(root: Path, task: str) -> dict[str, Any]:
    """Read-only inspection of handoff staleness, unpublished material and active gates."""
    if not TASK_ID.fullmatch(task):
        raise ValueError(f"Invalid task ID: {task!r}")
    resolved = resolve_task(root, task)
    if resolved is None:
        raise ValueError(f"Missing task record: {task}")
    record, owner_repo = resolved
    state = _load_checkpoint(root, task)
    view = guidance(record, state, root=root, default_repo=owner_repo)

    handoff_text = view["handoff"]
    handoff_fields = fields(handoff_text or "", []) if handoff_text else {}
    recorded_edits = handoff_fields.get("Local edits", "none")

    repo_rel = view["repository"] or "."
    repo_path = root if repo_rel == "." else root / repo_rel
    dirty_paths = (
        _live_dirty_paths(repo_path)
        if repo_path.exists() and repo_path.resolve() == repo_path
        else []
    )
    has_unpublished = recorded_edits.lower() != "none" or bool(dirty_paths)

    stale_markers = (
        "Handoff revision differs from current HEAD.",
        "Recorded revision is missing or outside current history.",
        "Cannot verify revision.",
        "Conflicting ",
        "Handoff lacks ",
    )
    stale = any(any(marker in w for marker in stale_markers) for w in view["warnings"])

    gates: list[str] = []
    if view["pending_approval"]:
        gates.append(f"pending-approval: {view['pending_approval']}")
    if view["acceptance"] == "pending":
        gates.append("acceptance-pending")
    if view["stage"] in ("blocked", "awaiting-acceptance"):
        gates.append(f"checkpoint-{view['stage']}")
    for warning in view["warnings"]:
        gates.append(f"warning: {warning}")

    can_retire = (
        handoff_text is not None
        and view["outcome"] == "delivered"
        and not stale
        and not has_unpublished
        and not gates
    )
    return {
        "task": task,
        "has_handoff": handoff_text is not None,
        "outcome": view["outcome"],
        "stage": view["stage"],
        "repository": repo_rel,
        "revision": view["revision"],
        "stale": stale,
        "unpublished_material": {
            "recorded_local_edits": recorded_edits,
            "live_dirty_paths": dirty_paths,
            "has_unpublished": has_unpublished,
        },
        "outstanding_gates": gates,
        "can_retire_handoff": can_retire,
        "requires_owner_consent": True,
    }


def refresh_handoff_preserving_gates(
    handoff_text: str,
    *,
    new_revision: str,
    new_evidence: str,
) -> str:
    """Update Revision and Evidence in a handoff while preserving all gates and local edits."""
    if not SHA40.fullmatch(new_revision):
        raise ValueError("Handoff refresh requires a full 40-character commit SHA.")
    if not new_evidence.strip() or len(new_evidence.splitlines()) != 1:
        raise ValueError("Evidence must be a single non-empty line.")

    existing = fields(handoff_text, [])
    if not existing.get("Pending approval") or not existing.get("Local edits"):
        raise ValueError(
            "Handoff must retain explicit Pending approval and Local edits fields."
        )

    lines = handoff_text.splitlines()
    updated_rev = False
    updated_ev = False
    out: list[str] = []
    for line in lines:
        if line.startswith("Revision:"):
            out.append(f"Revision: {new_revision}")
            updated_rev = True
        elif line.startswith("Evidence:"):
            out.append(f"Evidence: {new_evidence.strip()}")
            updated_ev = True
        else:
            out.append(line)
    if not updated_rev or not updated_ev:
        raise ValueError("Handoff missing Revision or Evidence line to refresh.")
    return "\n".join(out) + ("\n" if handoff_text.endswith("\n") else "")
