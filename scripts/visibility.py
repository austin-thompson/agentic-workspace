"""Phase 9.5 visibility: redacted progress/blockers and idempotent event replay."""

import json
import os
import re
from collections.abc import Callable
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from lifecycle import inspect_handoff

SUPPORTED_SCHEMA = 1

_SECRET_PATTERNS = (
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"(?i)\b(token|password|secret|api[_-]?key)\s*[:=]\s*\S+"),
)
_HOME_PATH_PATTERNS = (
    re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"']+"),
    re.compile(r"/Users/[^/\s\"']+"),
    re.compile(r"/home/[^/\s\"']+"),
)


def redact_text(text: str) -> str:
    """Mask credential-like tokens and local user-home paths."""
    result = text
    for pattern in _SECRET_PATTERNS:
        result = pattern.sub("[REDACTED]", result)
    for pattern in _HOME_PATH_PATTERNS:
        result = pattern.sub("<user-home>", result)
    return result


def visibility_snapshot(root: Path, task: str) -> dict[str, Any]:
    """Build a read-only, redacted schema 1 visibility view for a task."""
    info = inspect_handoff(root, task)
    blockers = [redact_text(gate) for gate in info["outstanding_gates"]]
    if info["unpublished_material"]["has_unpublished"]:
        blockers.append("unpublished-local-edits")
    return {
        "schema": SUPPORTED_SCHEMA,
        "read_only": True,
        "task": info["task"],
        "repository": info["repository"],
        "stage": info["stage"],
        "outcome": info["outcome"],
        "stale": info["stale"],
        "blocked": bool(blockers),
        "blockers": blockers,
        "has_unpublished": info["unpublished_material"]["has_unpublished"],
    }


class EventReplayLedger:
    """Idempotent event log ensuring replaying an event never duplicates an action."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._processed: dict[str, str] = {}
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf8"))
            if (
                not isinstance(raw, dict)
                or type(raw.get("schema")) is not int
                or raw["schema"] != SUPPORTED_SCHEMA
            ):
                raise ValueError("Unsupported event ledger schema")
            entries = raw.get("events")
            if not isinstance(entries, dict):
                raise ValueError("Invalid event ledger entries")
            self._processed = {str(k): str(v) for k, v in entries.items()}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"schema": SUPPORTED_SCHEMA, "events": self._processed}
        with NamedTemporaryFile(dir=self.path.parent, delete=False) as out:
            tmp = Path(out.name)
        try:
            with tmp.open("w", encoding="utf8") as fh:
                json.dump(payload, fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            tmp.replace(self.path)
        finally:
            tmp.unlink(missing_ok=True)

    def dispatch(
        self,
        event_id: str,
        action: str,
        callback: Callable[[], Any],
    ) -> dict[str, Any]:
        """Run callback at most once per event_id; duplicates are safely skipped."""
        if not event_id.strip():
            raise ValueError("event_id must be non-empty")
        if event_id in self._processed:
            return {
                "event_id": event_id,
                "action": action,
                "duplicate": True,
                "executed": False,
            }
        result = callback()
        self._processed[event_id] = action
        self._save()
        return {
            "event_id": event_id,
            "action": action,
            "duplicate": False,
            "executed": True,
            "result": result,
        }
