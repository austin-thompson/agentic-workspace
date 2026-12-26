"""Merge portable task evidence with a local checkpoint for read-only guidance."""

import json
import re
import subprocess
from pathlib import Path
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
SHA40 = re.compile(r"[0-9a-f]{40}")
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


def load_checkpoint(root: Path, task: str) -> Checkpoint:
    if not TASK_ID.fullmatch(task):
        raise ValueError(
            "Expected a phase or project task ID such as P0-001 or OSRS-005"
        )
    folder = root / "scratch" / "runs" / task
    if folder.resolve() != folder or any(
        p.is_symlink() for p in (folder, *list(folder.parents)[:2])
    ):
        raise ValueError("Unsafe checkpoint path")
    path = folder / "state.json"
    if path.is_symlink():
        raise ValueError("Unsafe checkpoint file")
    try:
        raw: object = (
            json.loads(path.read_text(encoding="utf8"))
            if path.exists()
            else {"task": task, "stage": "ready", "failures": 0, "history": []}
        )
    except ValueError as error:
        raise ValueError("Invalid checkpoint JSON") from error
    return parse_checkpoint(TaskId(task), raw)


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
    if not SHA40.fullmatch(revision):
        return "Cannot verify revision. Supply a full commit SHA."
    if repository != "." and repository not in registered_repos(root):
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


def load_registry(root: Path, *, strict: bool = False) -> list[tuple[str, str, str]]:
    registry = root / "config/repos.yaml"
    if not registry.is_file():
        if strict:
            raise ValueError("Registry header or entries")
        return []
    rows = registry.read_text(encoding="utf8").splitlines()
    if not rows or rows[0] != "repositories:" or len(rows) <= 1:
        if strict:
            raise ValueError("Registry header or entries")
        return []
    entries: list[tuple[str, str, str]] = []
    for i in range(1, len(rows), 3):
        m_path = re.fullmatch(
            r"  - path: (repo/[a-zA-Z0-9_][-a-zA-Z0-9._]*)", rows[i], re.ASCII
        )
        if not m_path:
            if strict:
                raise ValueError("Registry path")
            continue
        m_remote = (
            re.fullmatch(
                r"    remote: ([a-zA-Z0-9_][-a-zA-Z0-9._]*)", rows[i + 1], re.ASCII
            )
            if i + 1 < len(rows)
            else None
        )
        if not m_remote:
            if strict:
                raise ValueError("Registry remote")
            continue
        m_branch = (
            re.fullmatch(
                r"    default_branch: ([a-zA-Z0-9_][-a-zA-Z0-9._/]*)",
                rows[i + 2],
                re.ASCII,
            )
            if i + 2 < len(rows)
            else None
        )
        if not m_branch:
            if strict:
                raise ValueError("Registry branch")
            continue
        entries.append((m_path.group(1), m_remote.group(1), m_branch.group(1)))
    return entries


def registered_repos(root: Path) -> list[str]:
    return [path for path, _, _ in load_registry(root)]


def task_roots(root: Path) -> list[tuple[str, Path]]:
    root = root.resolve()
    tasks_dir = root / "tasks"
    if (
        not tasks_dir.is_dir()
        or tasks_dir.is_symlink()
        or tasks_dir.resolve() != tasks_dir
    ):
        raise ValueError("Missing or unsafe tasks directory")
    roots: list[tuple[str, Path]] = [(".", tasks_dir)]
    for rel in registered_repos(root):
        repo_dir = root / rel
        if not repo_dir.is_dir():
            continue
        if repo_dir.is_symlink() or repo_dir.resolve() != repo_dir:
            raise ValueError(f"Unsafe repository path: {rel}")
        repo_tasks = repo_dir / "tasks"
        if not repo_tasks.exists() and not repo_tasks.is_symlink():
            continue
        if (
            not repo_tasks.is_dir()
            or repo_tasks.is_symlink()
            or repo_tasks.resolve() != repo_tasks
        ):
            raise ValueError(f"Unsafe task directory: {rel}/tasks")
        roots.append((rel, repo_tasks))
    return roots


def discover_tasks(root: Path) -> list[tuple[str, Path, str]]:
    found: dict[str, tuple[Path, str]] = {}
    for owner_repo, tasks_dir in task_roots(root):
        for path in sorted(tasks_dir.glob("*.md")):
            task = path.stem
            if not TASK_ID.fullmatch(task):
                continue
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("Unsafe task path")
            if task in found:
                prev_repo = found[task][1]
                raise ValueError(
                    f"Duplicate task ID {task} in {prev_repo} and {owner_repo}"
                )
            found[task] = (path, owner_repo)
    return [(task, *found[task]) for task in sorted(found)]


def resolve_task(root: Path, task: str) -> tuple[Path, str] | None:
    if not TASK_ID.fullmatch(task):
        raise ValueError(f"Invalid task ID: {task!r}")
    matches: list[tuple[Path, str]] = []
    for owner_repo, tasks_dir in task_roots(root):
        path = tasks_dir / (task + ".md")
        if not path.exists() and not path.is_symlink():
            continue
        if path.is_symlink() or path.resolve() != path:
            raise ValueError("Unsafe task path")
        if path.is_file():
            matches.append((path, owner_repo))
    if len(matches) > 1:
        repos = " and ".join(owner for _, owner in matches)
        raise ValueError(f"Duplicate task ID {task} in {repos}")
    return matches[0] if matches else None


def guidance(path, state, root=None, default_repo=None):
    task = path.stem
    workspace_root = Path(root).resolve() if root is not None else path.parent.parent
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
    present = (workspace_root / "scratch/runs" / task / "state.json").is_file()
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
    if default_repo and default_repo != "." and repo in ("", "."):
        repo = default_repo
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
        issue = revision_warning(
            workspace_root, task, repo, revision, handoff is not None
        )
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
