"""Compare subprocess outcomes without requiring installed project tools."""

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from native import CHECKS, native, resolve_tool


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
        assert native(root, caller, "check", "custom")["status"] == "passed"
        try:
            for cmd, status, code in [
                ([sys.executable, "-c", "pass"], "passed", 0),
                ([sys.executable, "-c", "raise SystemExit(9)"], "failed", 9),
                ([str(root / "absent")], "unavailable", 127),
            ]:
                CHECKS["."] = {"test": [cmd]}
                result = native(root, caller, "test")
                assert (result["status"], result["code"]) == (status, code), result
        finally:
            CHECKS.clear()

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
