"""Merge portable task evidence with a local checkpoint for read-only guidance."""

import re
import subprocess
from typing import NewType, TypedDict

NEXT = {
    "ready": "Check the baseline and start the task.",
    "working": "Inspect the diff, finish the next action and verify with evidence.",
    "blocked": "Resolve the blocker and obtain required approval before resume.",
    "verified": "Obtain independent review and record the result.",
    "awaiting-acceptance": "Stop for human acceptance.",
    "accepted": "Complete. Retain the evidence.",
}

# Phase numbers identify records independently of the current roadmap.
_PHASE = r"P(?:0|[1-9][0-9]*)"
_NUMBER = r"[0-9]{3}"
PHASE_ID = re.compile(rf"{_PHASE}-{_NUMBER}")
TASK_ID = re.compile(rf"(?:{_PHASE}|[A-Z]+)-{_NUMBER}")
FIELDS = (
    "Status",
    "Repository",
    "Revision",
    "Evidence",
    "Pending approval",
    "Next",
    "Local edits",
    "Acceptance",
)
COMPLETE = {"complete", "accepted", "done", "delivered"}


TaskId = NewType("TaskId", str)


class Checkpoint(TypedDict):
    schema: int
    task: TaskId
    stage: str
    failures: int
    history: list[list[str]]


def parse_checkpoint(task: TaskId, raw: object) -> Checkpoint:
    if (
        not TASK_ID.fullmatch(task)
        or not isinstance(raw, dict)
        or raw.get("task") != task
    ):
        raise ValueError("Invalid checkpoint for " + task)
    version = raw.get("schema", 1)
    if type(version) is not int or version != 1:
        raise ValueError("Unsupported checkpoint schema for " + task)
    stage, count, history = raw.get("stage"), raw.get("failures"), raw.get("history")
    if (
        not isinstance(stage, str)
        or stage not in NEXT
        or type(count) is not int
        or count < 0
        or not isinstance(history, list)
        or any(
            not isinstance(row, list)
            or len(row) != 2
            or not all(isinstance(x, str) for x in row)
            for row in history
        )
    ):
        raise ValueError("Invalid checkpoint for " + task)
    return Checkpoint(schema=1, task=task, stage=stage, failures=count, history=history)


def fields(text: str, warnings: list[str]) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep and key in FIELDS:
            if key in result:
                warnings.append(f"Duplicate {key} field.")
            result[key] = value.strip()
    return result


def revision_warning(root, task, repository, revision, snapshot):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        return "Cannot verify revision. Supply a full commit SHA."
    if repository != ".":
        registry = (root / "config/repos.yaml").read_text(encoding="utf8")
        if repository not in re.findall(
            r"^  - path: (repo/[\w][-\w.]*)$", registry, re.ASCII | re.MULTILINE
        ):
            return "Repository is not registered."
    repo = root / repository
    if repo.resolve() != repo or not (repo / ".git").exists():
        return "Repository unavailable. Restore the registered checkout."

    def git(*args):
        return subprocess.run(
            ["git", "--no-replace-objects", *args],
            cwd=repo,
            capture_output=True,
            check=False,
        )

    head = git("rev-parse", "--verify", "HEAD")
    if (
        head.returncode
        or git("merge-base", "--is-ancestor", revision, "HEAD").returncode
    ):
        return "Recorded revision is missing or outside current history."
    if not snapshot or head.stdout.strip().decode("ascii") == revision:
        return None
    # A workspace handoff cannot include the hash of its own commit.
    if (
        repository != "."
        or git(
            "diff",
            "--quiet",
            "--no-ext-diff",
            revision,
            "HEAD",
            "--",
            ".",
            f":(exclude)tasks/{task}.md",
            f":(exclude)tasks/{task}-handoff.md",
        ).returncode
    ):
        return "Handoff revision differs from current HEAD."
    return None


def guidance(path, state):
    task = path.stem
    root = path.parent.parent
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Unsafe task path")
    body = path.read_text(encoding="utf8")
    note = path.with_name(task + "-handoff.md")
    if note.is_symlink() or note.resolve() != note:
        raise ValueError("Unsafe handoff path")
    handoff = note.read_text(encoding="utf8") if note.exists() else None
    warnings: list[str] = []
    record = fields(body, warnings)
    transfer = fields(handoff or "", warnings)
    for key in sorted((record.keys() & transfer.keys()) - {"Evidence"}):
        if record[key] != transfer[key]:
            warnings.append(f"Conflicting {key} fields.")
    info = record | transfer
    stage = state["stage"]
    acceptance = record.get("Acceptance")
    if "Acceptance" in transfer or acceptance not in (None, "pending", "recorded"):
        warnings.append("Check the task's Acceptance marker.")
    if acceptance == "pending" and stage not in (
        "ready",
        "verified",
        "awaiting-acceptance",
    ):
        warnings.append("Pending acceptance conflicts with the local checkpoint.")
    if acceptance == "recorded" and stage not in ("ready", "accepted"):
        warnings.append("Recorded acceptance conflicts with the local checkpoint.")
    present = (root / "scratch/runs" / task / "state.json").is_file()
    status = info.get("Status", "").lower()
    delivered = status in COMPLETE
    evidence = "\n".join(
        dict.fromkeys(
            section["Evidence"]
            for section in (record, transfer)
            if section.get("Evidence")
        )
    )
    repo = info.get("Repository", "")
    revision = info.get("Revision", "")
    pending = info.get("Pending approval", "")
    if pending.lower() == "none":
        pending = ""
    if status in {"blocked", "awaiting-acceptance", "pending"}:
        warnings.append(f"Resolve recorded status {status} before continuing.")
    elif (
        status
        and not delivered
        and status not in {"active", "planned", "working", "ready"}
    ):
        warnings.append("Unrecognized task status.")
    if delivered and not record.get("Evidence"):
        warnings.append("Completed task lacks recorded evidence.")
    if delivered and stage in ("working", "blocked"):
        warnings.append("Delivery conflicts with the local checkpoint.")
    if handoff is not None:
        for key in (
            "Repository",
            "Revision",
            "Evidence",
            "Pending approval",
            "Next",
            "Local edits",
        ):
            if not transfer.get(key):
                warnings.append(f"Handoff lacks {key}.")
        if transfer.get("Local edits", "none").lower() != "none":
            warnings.append("Verify unpublished edits in the original checkout.")
    if revision or "Revision" in info:
        issue = revision_warning(root, task, repo, revision, handoff is not None)
        if issue:
            warnings.append(issue)

    group, next_step = stage, NEXT[stage]
    if stage == "ready" and delivered:
        group = "delivered"
        next_step = "Delivered. Check any outstanding acceptance before further work."
    elif stage == "ready" and (handoff is not None or evidence):
        group = "recover"
        next_step = "Verify recorded progress, then use start with recovery evidence."
    if group in ("recover", "working") and info.get("Next"):
        next_step += " " + info["Next"]
    if pending:
        group = "review-needed"
        next_step = "Wait for approval. " + pending
    if warnings:
        group = "review-needed"
        next_step = "Verify discrepancies before edits. " + " ".join(warnings)
        if pending:
            next_step += " Pending approval: " + pending
    gate = stage
    if stage == "ready" and acceptance == "pending":
        gate = "awaiting-acceptance"
    elif stage == "ready" and acceptance == "recorded":
        group, next_step = (
            "delivered",
            "Owner acceptance recorded. Retain the evidence.",
        )
        if warnings or pending:
            group, next_step = (
                "review-needed",
                "Verify the acceptance record and outstanding gates.",
            )
    if gate in ("blocked", "awaiting-acceptance", "accepted"):
        group = gate
        if warnings or pending:
            next_step = NEXT[gate] + " " + next_step
        else:
            next_step = NEXT[gate]
    return {
        "id": task,
        "stage": stage,
        "group": group,
        "next": next_step,
        "acceptance": acceptance,
        "failures": state["failures"],
        "checkpoint_present": present,
        "outcome": "delivered" if delivered else status or "unknown",
        "evidence": evidence,
        "repository": repo,
        "revision": revision,
        "pending_approval": pending,
        "recorded_next": info.get("Next", ""),
        "warnings": warnings,
        "record": body,
        "handoff": handoff,
        "history": state["history"],
    }
