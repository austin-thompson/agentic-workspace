"""Compare subprocess outcomes without requiring installed project tools."""

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from native import native, resolve_tool, validate_checks_config


def contract():
    with TemporaryDirectory() as tmp:
        # Match the CLI root even when Windows TEMP uses a short path alias.
        root = Path(tmp).resolve()
        (root / ".git").mkdir()
        (root / "config").mkdir()
        (root / "repo/custom/.git").mkdir(parents=True)
        (root / "config/checks.json").write_text(
            json.dumps(
                {
                    "schema": 1,
                    "projects": {
                        "custom": {
                            "lint": [["$PYTHON", "-c", "pass"]],
                            "types": [["$PYTHON", "-c", "pass"]],
                            "test": [["$PYTHON", "-c", "pass"]],
                        },
                    },
                }
            ),
            encoding="utf8",
        )
        caller = {"kind": "workspace", "projects": ["repo/unknown", "repo/custom"]}
        assert native(root, caller, "test", "unknown")["status"] == "unsupported"
        passed_check = native(root, caller, "check", "custom")
        assert passed_check["status"] == "passed"
        assert passed_check["executed_count"] == 3

        # Empty or missing required suites MUST fail, never silently pass.
        for action in ("lint", "types", "test", "check"):
            empty_missing = native(root, caller, action, checks_override={".": {}})
            assert empty_missing["status"] == "failed" and empty_missing["code"] == 2, (
                action,
                empty_missing,
            )
            empty_list = native(
                root,
                caller,
                action,
                checks_override={".": {"lint": [], "types": [], "test": []}},
            )
            assert empty_list["status"] == "failed" and empty_list["code"] == 2, (
                action,
                empty_list,
            )

        # Malformed command definition must be rejected before execution.
        try:
            native(
                root,
                caller,
                "test",
                checks_override={".": {"test": ["not-a-list"]}},
            )
        except ValueError as exc:
            assert "Invalid test check command" in str(exc)
        else:
            raise AssertionError("Expected ValueError for malformed command")

        # Static config validator catches empty suites and unknown keys.
        cfg_errors = validate_checks_config(
            {".": {"lint": [], "types": [["mypy"]], "extra": True}}
        )
        assert any("missing required 'test'" in err for err in cfg_errors), cfg_errors
        assert any("contains no commands" in err for err in cfg_errors), cfg_errors
        assert any("unknown checks key" in err for err in cfg_errors), cfg_errors

        for cmd, status, code in [
            ([sys.executable, "-c", "pass"], "passed", 0),
            ([sys.executable, "-c", "raise SystemExit(9)"], "failed", 9),
            ([str(root / "absent")], "unavailable", 127),
        ]:
            result = native(
                root, caller, "test", checks_override={".": {"test": [cmd]}}
            )
            assert (result["status"], result["code"]) == (status, code), result

        # Verify venv resolution uses present binaries and falls back cleanly when absent.
        venv_bin = root / ".venv" / ("Scripts" if os.name == "nt" else "bin")
        venv_bin.mkdir(parents=True)
        suffix = ".exe" if os.name == "nt" else ""
        fake_mypy = venv_bin / ("mypy" + suffix)
        fake_mypy.write_text("", encoding="utf8")
        resolved = resolve_tool(["mypy", "scripts"], root, use_venv=True)
        assert resolved[0] == str(fake_mypy), resolved
        fallback = resolve_tool(["absent_tool", "--version"], root, use_venv=True)
        assert fallback == ["absent_tool", "--version"], fallback


if __name__ == "__main__":
    contract()
