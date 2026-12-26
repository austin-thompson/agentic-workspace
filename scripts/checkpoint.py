"""Single-writer checkpoints with a shareable owner acceptance marker."""

import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from task_state import TASK_ID, TaskId, guidance, parse_checkpoint, resolve_task


def marked_bytes(raw, marker):
    # Preserve existing line endings and never copy local evidence into Markdown.
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    line = b"Acceptance: " + marker.encode("ascii")
    lines = raw.splitlines(keepends=True)
    for index, old in enumerate(lines):
        if old.startswith(b"Acceptance:"):
            lines[index] = line + newline
            break
    else:
        lines.append(newline + line + newline)
    return b"".join(lines)


def replace_record(record, data):
    with NamedTemporaryFile(dir=record.parent, delete=False) as out:
        tmp = Path(out.name)
    try:
        tmp.write_bytes(data)
        tmp.chmod(record.stat().st_mode)
        tmp.replace(record)
    finally:
        tmp.unlink(missing_ok=True)


root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("task")
parser.add_argument(
    "event",
    choices=[
        "start",
        "status",
        "verify",
        "fail",
        "review",
        "block",
        "resume",
        "accept",
    ],
)
parser.add_argument("evidence", nargs="?", default="")
args = parser.parse_args()
if not TASK_ID.fullmatch(args.task):
    parser.error("Expected a phase or project task ID such as P0-001 or OSRS-005")
folder = root / "scratch" / "runs" / args.task
if folder.resolve() != folder or any(
    p.is_symlink() for p in (folder, *list(folder.parents)[:2])
):
    parser.error("Unsafe checkpoint path")
path = folder / "state.json"
if path.is_symlink():
    parser.error("Unsafe checkpoint file")
try:
    state = (
        json.loads(path.read_text(encoding="utf8"))
        if path.exists()
        else {"task": args.task, "stage": "ready", "failures": 0, "history": []}
    )
except ValueError:
    parser.error("Invalid checkpoint JSON")
try:
    state = parse_checkpoint(TaskId(args.task), state)
except ValueError as error:
    parser.error(str(error))
stage = state["stage"]
if args.event != "status":
    if not args.evidence.strip():
        parser.error("Supply a short evidence reference")
    transitions = {
        ("ready", "start"): "working",
        ("working", "verify"): "verified",
        ("verified", "review"): "awaiting-acceptance",
        ("awaiting-acceptance", "accept"): "accepted",
        ("blocked", "resume"): "working",
    }
    target: str | None
    if stage in ("working", "verified") and args.event == "fail":
        state["failures"] += 1
        target = "blocked" if state["failures"] >= 3 else "working"
    elif stage in ("working", "verified") and args.event == "block":
        target = "blocked"
    else:
        target = transitions.get((stage, args.event))
    if not target:
        parser.error("Invalid transition")
    try:
        resolved = resolve_task(root, args.task)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    record, owner_repo = (
        resolved
        if resolved is not None
        else (root / "tasks" / (args.task + ".md"), ".")
    )
    marker = None
    if record.exists() or record.is_symlink():
        try:
            view = guidance(record, state, root=root, default_repo=owner_repo)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        gated = view["warnings"] or view["pending_approval"]
        restarting = args.event == "start" and (
            view["outcome"] == "delivered" or view["acceptance"]
        )
        if args.event not in ("fail", "block") and (gated or restarting):
            parser.error(view["next"])
        if args.event in ("review", "accept"):
            marker = "pending" if args.event == "review" else "recorded"
    state["stage"] = target
    state["history"].append([args.event, args.evidence])
    folder.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=folder, delete=False) as out:
        tmp = Path(out.name)
    try:
        with tmp.open("w", encoding="utf8") as fh:
            json.dump(state, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        if marker:
            original = record.read_bytes()
            updated = marked_bytes(original, marker)
            replace_record(record, updated)
        try:
            tmp.replace(path)
        except OSError:
            if marker and record.read_bytes() == updated:
                replace_record(record, original)
            raise
    finally:
        tmp.unlink(missing_ok=True)
print(json.dumps(state))
