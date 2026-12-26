"""Schema 1 JSON contract validation and safe read-only client parsers."""

from typing import Any

SUPPORTED_SCHEMA = 1


class ContractError(ValueError):
    """Raised when a workspace JSON payload violates schema 1."""


class UnsupportedSchemaError(ContractError):
    """Raised when a payload declares a schema version other than 1."""


def _is_int(value: object) -> bool:
    return type(value) is int


def _require_keys(
    obj: object, spec: dict[str, tuple[type, ...] | type], label: str
) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise ContractError(f"{label} must be an object")
    for key, expected in spec.items():
        if key not in obj:
            raise ContractError(f"{label} missing required key: {key}")
        val = obj[key]
        if expected is int:
            if not _is_int(val):
                raise ContractError(f"{label}.{key} must be int")
        elif isinstance(expected, tuple) and int in expected and type(val) is bool:
            if bool not in expected:
                raise ContractError(f"{label}.{key} must not be bool")
        elif not isinstance(val, expected):
            raise ContractError(f"{label}.{key} has invalid type")
    return obj


def validate_envelope(raw: object) -> dict[str, Any]:
    """Validate the top-level schema 1 envelope."""
    if not isinstance(raw, dict):
        raise ContractError("Envelope must be a JSON object")
    version = raw.get("schema")
    if not _is_int(version) or version != SUPPORTED_SCHEMA:
        raise UnsupportedSchemaError(f"Unsupported schema version: {version!r}")
    for key in ("ok", "code", "data", "error"):
        if key not in raw:
            raise ContractError(f"Envelope missing required key: {key}")
    if type(raw["ok"]) is not bool:
        raise ContractError("Envelope.ok must be bool")
    if not _is_int(raw["code"]):
        raise ContractError("Envelope.code must be int")
    if raw["ok"] != (raw["code"] == 0):
        raise ContractError("Envelope.ok disagrees with code")
    if raw["error"] is not None and not isinstance(raw["error"], str):
        raise ContractError("Envelope.error must be str or null")
    return raw


def validate_command_payload(command: str, raw: object) -> dict[str, Any]:
    """Validate both the schema 1 envelope and command-specific data payload."""
    env = validate_envelope(raw)
    data = env["data"]
    if command == "context":
        _require_keys(
            data,
            {
                "workspace": str,
                "kind": str,
                "project": (str, type(None)),
                "projects": list,
                "repository": (str, type(None)),
                "branch": str,
                "revision": str,
                "dirty": bool,
            },
            "context",
        )
    elif command == "tasks":
        if not isinstance(data, list):
            raise ContractError("tasks must be a list")
        for row in data:
            _require_keys(
                row,
                {
                    "id": str,
                    "title": str,
                    "stage": str,
                    "group": str,
                    "next": str,
                    "outcome": str,
                    "checkpoint_present": bool,
                },
                "tasks.row",
            )
    elif command == "handoff":
        _require_keys(
            data,
            {
                "id": str,
                "stage": str,
                "group": str,
                "next": str,
                "acceptance": (str, type(None)),
                "failures": int,
                "checkpoint_present": bool,
                "outcome": str,
                "evidence": str,
                "repository": str,
                "revision": str,
                "pending_approval": str,
                "recorded_next": str,
                "warnings": list,
                "record": str,
                "handoff": (str, type(None)),
                "history": list,
            },
            "handoff",
        )
    elif command == "housekeeping":
        _require_keys(
            data,
            {
                "repositories": dict,
                "online": bool,
                "complete": bool,
                "scratch_entries": int,
                "findings": list,
                "finding_count": int,
            },
            "housekeeping",
        )
    elif command == "native_check":
        obj = _require_keys(
            data,
            {"target": str, "status": str, "code": int, "checks": list},
            "native_check",
        )
        for item in obj["checks"]:
            _require_keys(
                item,
                {
                    "command": list,
                    "code": (int, type(None)),
                    "status": str,
                    "check": str,
                },
                "native_check.item",
            )
    else:
        raise ContractError(f"Unknown contract command: {command}")
    return env


def parse_client_view(client: str, raw: object) -> dict[str, Any]:
    """Safely interpret a handoff JSON envelope for AgentDash or Switchboard.

    Both clients fail closed on unknown schema versions or malformed payloads
    and never grant authority or mutate workspace state.
    """
    if client not in ("agentdash", "switchboard"):
        raise ValueError(f"Unsupported client: {client}")
    try:
        env = validate_command_payload("handoff", raw)
    except UnsupportedSchemaError as err:
        return {
            "client": client,
            "supported": False,
            "read_only": True,
            "reason": str(err),
            "action": "stop-unsupported-schema",
        }
    except ContractError as err:
        return {
            "client": client,
            "supported": False,
            "read_only": True,
            "reason": str(err),
            "action": "stop-invalid-payload",
        }

    data = env["data"]
    blocked = bool(
        data["warnings"] or data["pending_approval"] or data["stage"] == "blocked"
    )
    if client == "agentdash":
        return {
            "client": "agentdash",
            "supported": True,
            "read_only": True,
            "task_id": data["id"],
            "stage": data["stage"],
            "group": data["group"],
            "repository": data["repository"],
            "blocked": blocked,
            "warnings": list(data["warnings"]),
            "pending_approval": data["pending_approval"],
            "next": data["next"],
        }
    return {
        "client": "switchboard",
        "supported": True,
        "read_only": True,
        "task_id": data["id"],
        "repository": data["repository"],
        "revision": data["revision"],
        "group": data["group"],
        "blocked": blocked,
        "pending_approval": data["pending_approval"],
        "action": "present-gate" if blocked else "ready-for-owner-instruction",
        "next": data["next"],
    }
