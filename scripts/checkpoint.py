"""Single-writer checkpoints with a shareable owner acceptance marker."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from task_state import guidance, load_checkpoint, resolve_task
from ws_io import atomic_write_json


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


def main(argv: list[str] | None = None) -> None:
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
    parser.add_argument(
        "--actor",
        choices=["owner", "agent"],
        default="owner",
        help="Identify caller role; agents cannot self-record owner acceptance.",
    )
    args = parser.parse_args(argv)
    try:
        state = load_checkpoint(root, args.task)
    except ValueError as error:
        parser.error(str(error))
    folder = root / "scratch" / "runs" / args.task
    path = folder / "state.json"
    stage = state["stage"]
    if args.event != "status":
        if not args.evidence.strip():
            parser.error("Supply a short evidence reference")
        if args.event == "accept" and args.actor == "agent":
            parser.error("Agents cannot record owner acceptance")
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
        original: bytes | None = None
        updated: bytes | None = None

        def _mark_record() -> None:
            nonlocal original, updated
            if marker:
                original = record.read_bytes()
                updated = marked_bytes(original, marker)
                replace_record(record, updated)

        def _rollback_record() -> None:
            if (
                marker
                and original is not None
                and updated is not None
                and record.read_bytes() == updated
            ):
                replace_record(record, original)

        atomic_write_json(
            path,
            state,
            before_replace=_mark_record,
            on_replace_error=_rollback_record,
        )
    print(json.dumps(state))


if __name__ == "__main__":
    main()
