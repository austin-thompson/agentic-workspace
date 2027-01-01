"""Phase 9.3 task lifecycle: verified evidence, stale handoff detection and gate preservation."""

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from task_state import (
    SHA40,
    TASK_ID,
    fields,
    guidance,
    load_checkpoint,
    resolve_task,
)
from ws_io import atomic_write_json, git_run, require_safe_path

SELF_APPROVAL_RE = re.compile(
    r"\b(?:agent-approved|self-approved|auto-accepted)\b|\[agent\]", re.IGNORECASE
)
COMPLETION_CRITERION_RE = re.compile(
    r"^(?:Done when|Completion criteria?|Observable criteria?):\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)


def _repo_receipt_path(root: Path, repository: str) -> Path:
    key = "workspace" if repository in (".", "") else repository.replace("/", "__")
    safe_key = re.sub(r"[^a-zA-Z0-9._-]", "_", key)
    return root / "scratch" / "runs" / "_verify" / f"{safe_key}.json"


def compute_tree_fingerprint(repo: Path) -> tuple[str, str]:
    """Return (head_sha, tree_fingerprint) covering HEAD, status, staged and unstaged diffs."""
    if not (repo / ".git").exists():
        raise ValueError(f"Not a Git repository: {repo}")
    head_proc = git_run(repo, "rev-parse", "--verify", "HEAD")
    if head_proc.returncode != 0:
        raise ValueError(f"Unable to resolve HEAD in {repo}")
    head = head_proc.stdout.strip()
    digest = hashlib.sha256()
    digest.update(head.encode("utf8"))
    status_proc = git_run(repo, "status", "--porcelain=v1", "-uall")
    filtered_status = "\n".join(
        line
        for line in status_proc.stdout.splitlines()
        if not line[3:].strip().replace("\\", "/").startswith("scratch/")
    )
    digest.update(b"\0")
    digest.update(filtered_status.encode("utf8"))
    for args in (
        ("diff", "--no-ext-diff", "--no-textconv"),
        ("diff", "--cached", "--no-ext-diff", "--no-textconv"),
    ):
        proc = git_run(repo, *args, text=False)
        digest.update(b"\0")
        digest.update(proc.stdout)
    return head, digest.hexdigest()


def record_verification_receipt(
    root: Path,
    *,
    repository: str,
    action: str,
    status: str,
    code: int,
    executed_count: int,
) -> Path | None:
    """Persist a local verification receipt under ignored scratch/runs/_verify/ on pass."""
    if status != "passed" or code != 0 or executed_count <= 0:
        return None
    repo_path = root if repository in (".", "") else root / repository
    if not (repo_path / ".git").exists():
        return None
    head, fingerprint = compute_tree_fingerprint(repo_path)
    receipt_path = _repo_receipt_path(root, repository)
    existing: dict[str, Any] = {}
    if receipt_path.is_file() and not receipt_path.is_symlink():
        try:
            loaded = json.loads(receipt_path.read_text(encoding="utf8"))
            if (
                isinstance(loaded, dict)
                and loaded.get("tree_fingerprint") == fingerprint
                and isinstance(loaded.get("checks"), dict)
            ):
                existing = dict(loaded["checks"])
        except (OSError, json.JSONDecodeError):
            existing = {}
    existing[action] = {
        "status": status,
        "code": code,
        "executed_count": executed_count,
        "recorded_at": datetime.now().astimezone().isoformat(),
    }
    payload = {
        "schema": 1,
        "repository": repository,
        "revision": head,
        "tree_fingerprint": fingerprint,
        "checks": existing,
    }
    atomic_write_json(receipt_path, payload)
    return receipt_path


def load_verification_receipt(
    root: Path, repository: str = "."
) -> dict[str, Any] | None:
    receipt_path = _repo_receipt_path(root, repository)
    if not receipt_path.is_file():
        return None
    require_safe_path(receipt_path, "Unsafe verification receipt path")
    data = json.loads(receipt_path.read_text(encoding="utf8"))
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError("Invalid verification receipt schema")
    return data


def check_verification_freshness(
    root: Path,
    *,
    repository: str = ".",
    required_actions: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Verify local verification receipt matches the live working tree."""
    from guard_git import make_finding

    findings: list[dict[str, Any]] = []
    repo_path = root if repository in (".", "") else root / repository
    if not (repo_path / ".git").exists():
        return findings
    try:
        receipt = load_verification_receipt(root, repository)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [
            make_finding(
                "delivery.invalid-receipt",
                "error",
                f"Local verification receipt is unreadable or malformed: {exc}",
                "Re-run `ws lint`, `ws types`, and `ws check` to record fresh verification evidence.",
            )
        ]

    if receipt is None:
        if required_actions:
            findings.append(
                make_finding(
                    "delivery.missing-verification",
                    "error",
                    f"No local verification receipt recorded for {repository}.",
                    f"Run required checks ({', '.join(required_actions)}) before delivery.",
                )
            )
        return findings

    live_head, live_fp = compute_tree_fingerprint(repo_path)
    if (
        receipt.get("revision") != live_head
        or receipt.get("tree_fingerprint") != live_fp
    ):
        findings.append(
            make_finding(
                "delivery.stale-evidence",
                "error",
                f"Working tree or HEAD changed after verification (recorded {str(receipt.get('revision', ''))[:7]}, current {live_head[:7]}).",
                "Re-run verification checks (`ws lint`, `ws types`, `ws check`) on the final working tree.",
            )
        )
        return findings

    checks = receipt.get("checks", {})
    check_all = checks.get("check") if isinstance(checks, dict) else None
    all_passed = (
        isinstance(check_all, dict)
        and check_all.get("status") == "passed"
        and check_all.get("executed_count", 0) > 0
    )
    for action in required_actions:
        if all_passed and action in ("lint", "types", "test"):
            continue
        entry = checks.get(action) if isinstance(checks, dict) else None
        if (
            not isinstance(entry, dict)
            or entry.get("status") != "passed"
            or entry.get("executed_count", 0) <= 0
        ):
            findings.append(
                make_finding(
                    "delivery.missing-verification",
                    "error",
                    f"Missing passing verification receipt for required action '{action}' on current tree.",
                    f"Run `ws {action}` (or `ws check`) on the current working tree before delivery.",
                )
            )
    return findings


def validate_task_delivery(root: Path, task: str) -> list[dict[str, Any]]:
    """Enforce observable completion criteria, gate preservation, non-self approval and fresh evidence."""
    from guard_git import make_finding

    findings: list[dict[str, Any]] = []
    if not TASK_ID.fullmatch(task):
        return [
            make_finding(
                "lifecycle.invalid-task-id",
                "error",
                f"Invalid task ID: {task!r}",
                "Supply a valid task ID such as P0-001 or OSRS-005.",
            )
        ]
    resolved = resolve_task(root, task)
    if resolved is None:
        return [
            make_finding(
                "lifecycle.missing-task",
                "error",
                f"Missing task record: {task}",
                "Create or locate the task Markdown file before running delivery checks.",
            )
        ]
    record, owner_repo = resolved
    rel_record = record.relative_to(root).as_posix()
    text = record.read_text(encoding="utf8")
    state = load_checkpoint(root, task)
    view = guidance(record, state, root=root, default_repo=owner_repo)

    # 1. Observable completion criterion required for substantial tasks.
    crit_match = COMPLETION_CRITERION_RE.search(text)
    if (
        not crit_match
        or not crit_match.group(1).strip()
        or crit_match.group(1).strip().startswith("<")
    ):
        findings.append(
            make_finding(
                "lifecycle.missing-criterion",
                "error",
                f"Task {task} lacks a concrete observable completion criterion (`Done when: ...`).",
                "Add a verifiable `Done when:` criterion to the task record.",
                path=rel_record,
            )
        )

    # 2. Preserve the 3-failure blocking rule.
    if (
        state["failures"] >= 3
        and state["stage"] != "blocked"
        and not any(ev == "resume" for ev, _ in state["history"])
    ):
        findings.append(
            make_finding(
                "lifecycle.retry-cap",
                "error",
                f"Task {task} has {state['failures']} recorded failures without entering blocked/resumed state.",
                "Stop after three failed repairs and record explicit unblock/resume evidence.",
                path=rel_record,
            )
        )

    # 3. Reject agent self-recorded owner acceptance.
    for event, evidence_text in state["history"]:
        if event == "accept" and SELF_APPROVAL_RE.search(evidence_text):
            findings.append(
                make_finding(
                    "lifecycle.self-approval",
                    "error",
                    f"Task {task} acceptance evidence indicates agent self-approval: {evidence_text!r}",
                    "Owner acceptance must be recorded explicitly by the owner, not self-approved by an agent.",
                    path=rel_record,
                )
            )

    # 4. Inspect handoff gates & staleness.
    handoff_view = inspect_handoff(root, task)
    if handoff_view["has_handoff"]:
        if handoff_view["stale"]:
            findings.append(
                make_finding(
                    "lifecycle.stale-handoff",
                    "error",
                    f"Task {task} handoff is stale against current repository history.",
                    "Refresh the handoff with the current revision and verified evidence while preserving gates.",
                    path=rel_record,
                )
            )
        for gate in handoff_view["outstanding_gates"]:
            findings.append(
                make_finding(
                    "lifecycle.open-gate",
                    "warning",
                    f"Task {task} has an active gate: {gate}",
                    "Resolve or obtain explicit owner approval for all open gates before closing.",
                    path=rel_record,
                )
            )

    # 5. Verification freshness check for verified/review/accepted tasks.
    target_repo = view["repository"] or owner_repo or "."
    require_fresh = (
        ("lint", "types")
        if state["stage"] in ("verified", "awaiting-acceptance", "accepted")
        else ()
    )
    findings.extend(
        check_verification_freshness(
            root, repository=target_repo, required_actions=require_fresh
        )
    )
    return findings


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
    proc = git_run(repo, "status", "--porcelain=v1", "-uall")
    if proc.returncode != 0:
        return []
    return [line[3:].strip() for line in proc.stdout.splitlines() if len(line) > 3]


def inspect_handoff(root: Path, task: str) -> dict[str, Any]:
    """Read-only inspection of handoff staleness, unpublished material and active gates."""
    if not TASK_ID.fullmatch(task):
        raise ValueError(f"Invalid task ID: {task!r}")
    resolved = resolve_task(root, task)
    if resolved is None:
        raise ValueError(f"Missing task record: {task}")
    record, owner_repo = resolved
    state = load_checkpoint(root, task)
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
