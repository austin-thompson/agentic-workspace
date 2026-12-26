"""Validate schema 1 JSON contracts and safe client parsing on synthetic fixtures."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from contracts import (
    ContractError,
    UnsupportedSchemaError,
    parse_client_view,
    validate_command_payload,
    validate_envelope,
)


def ws_json(root: Path, *args: str) -> dict[str, object]:
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            str(root / "scripts/ws.py"),
            "--json",
            *args,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf8",
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(f"FAIL ws --json {args}: {proc.stdout}{proc.stderr}")
    return json.loads(proc.stdout)


def test_live_workspace_commands() -> None:
    validate_command_payload("context", ws_json(ROOT, "context"))
    validate_command_payload("tasks", ws_json(ROOT, "tasks"))

    with TemporaryDirectory() as tmp:
        # Exercise handoff and native_check contracts against synthetic fixtures.
        root = Path(tmp).resolve()
        (root / ".git").mkdir()
        (root / "config").mkdir()
        (root / "tasks").mkdir()
        task_path = root / "tasks/P9-998.md"
        task_path.write_text(
            "# P9-998 Synthetic handoff fixture\n\n"
            "Status: active\n"
            "Repository: .\n"
            "Evidence: Synthetic checks passed.\n",
            encoding="utf8",
        )
        from task_state import Checkpoint, TaskId, guidance

        state = Checkpoint(
            schema=1, task=TaskId("P9-998"), stage="ready", failures=0, history=[]
        )
        handoff_envelope = {
            "schema": 1,
            "ok": True,
            "code": 0,
            "data": guidance(task_path, state),
            "error": None,
        }
        validate_command_payload("handoff", handoff_envelope)

        (root / "repo/synth/.git").mkdir(parents=True)
        (root / "config/checks.json").write_text(
            json.dumps(
                {
                    "schema": 1,
                    "projects": {
                        "synth": {
                            "lint": [["$PYTHON", "-c", "pass"]],
                            "types": [["$PYTHON", "-c", "pass"]],
                            "test": [["$PYTHON", "-c", "pass"]],
                        }
                    },
                }
            ),
            encoding="utf8",
        )
        from native import native

        report = native(
            root,
            {"kind": "workspace", "projects": ["repo/synth"]},
            "check",
            "synth",
        )
        envelope = {"schema": 1, "ok": True, "code": 0, "data": report, "error": None}
        validate_command_payload("native_check", envelope)

    synthetic_housekeeping: dict[str, object] = {
        "schema": 1,
        "ok": True,
        "code": 0,
        "data": {
            "repositories": {},
            "online": False,
            "complete": True,
            "scratch_entries": 0,
            "findings": [],
            "finding_count": 0,
        },
        "error": None,
    }
    validate_command_payload("housekeeping", synthetic_housekeeping)


def test_client_interpretation_and_unknown_versions() -> None:
    synthetic_handoff: dict[str, object] = {
        "schema": 1,
        "ok": True,
        "code": 0,
        "data": {
            "id": "P9-999",
            "stage": "ready",
            "group": "review-needed",
            "next": "Wait for approval. Confirm live call gate",
            "acceptance": None,
            "failures": 0,
            "checkpoint_present": False,
            "outcome": "active",
            "evidence": "synthetic fixture passed",
            "repository": "repo/switchboard",
            "revision": "a" * 40,
            "pending_approval": "Confirm live call gate",
            "recorded_next": "Run synthetic discovery",
            "warnings": [],
            "record": "# P9-999 Synthetic\n",
            "handoff": None,
            "history": [],
            "future_optional_field": {"ignored": True},
        },
        "error": None,
    }
    validate_command_payload("handoff", synthetic_handoff)

    dash = parse_client_view("agentdash", synthetic_handoff)
    assert dash["supported"] is True and dash["read_only"] is True
    assert dash["task_id"] == "P9-999" and dash["blocked"] is True
    assert dash["pending_approval"] == "Confirm live call gate"

    swb = parse_client_view("switchboard", synthetic_handoff)
    assert swb["supported"] is True and swb["read_only"] is True
    assert swb["repository"] == "repo/switchboard"
    assert swb["action"] == "present-gate"

    # Unknown schema versions must fail closed for both clients.
    for bad_schema in (2, 0, -1, "1", True, None):
        bad_env = dict(synthetic_handoff, schema=bad_schema)
        try:
            validate_envelope(bad_env)
        except UnsupportedSchemaError:
            pass
        else:
            raise AssertionError(f"Expected UnsupportedSchemaError for {bad_schema!r}")
        for client in ("agentdash", "switchboard"):
            view = parse_client_view(client, bad_env)
            assert view["supported"] is False and view["read_only"] is True
            assert view["action"] == "stop-unsupported-schema"

    # Malformed payloads must also fail closed.
    bad_payload = dict(synthetic_handoff, data={"id": "P9-999"})
    try:
        validate_command_payload("handoff", bad_payload)
    except ContractError:
        pass
    else:
        raise AssertionError("Expected ContractError for incomplete handoff data")
    for client in ("agentdash", "switchboard"):
        view = parse_client_view(client, bad_payload)
        assert view["supported"] is False and view["action"] == "stop-invalid-payload"


if __name__ == "__main__":
    test_live_workspace_commands()
    test_client_interpretation_and_unknown_versions()
    print("PASS schema 1 JSON contracts and client version safety", flush=True)
