"""Unit and integration tests for user-selectable verification engines (DEC-005)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT / "scripts"))

import verification_engine as ve


def _make_fake_hobglobin(folder: Path, exit_code: int, status: str) -> Path:
    """Create a cross-platform fake hobglobin executable emitting schema-1 JSON."""
    payload = json.dumps(
        {
            "schema": 1,
            "project": "demo",
            "status": status,
            "duration_ms": 12,
            "checks": [
                {
                    "name": "lint_01_python",
                    "program": "python",
                    "status": status,
                    "exit_code": exit_code,
                    "elapsed_ms": 10,
                }
            ],
        }
    )
    py_script = folder / "fake_hob.py"
    py_script.write_text(
        f"import sys\nprint({payload!r})\nsys.exit({exit_code})\n",
        encoding="utf-8",
    )
    if os.name == "nt":
        wrapper = folder / "fake_hob.cmd"
        wrapper.write_text(
            f'@echo off\r\n"{sys.executable}" -B "{py_script}" %*\r\n',
            encoding="utf-8",
            newline="",
        )
        return wrapper
    wrapper = folder / "fake_hob"
    wrapper.write_text(
        f'#!/usr/bin/env sh\nexec "{sys.executable}" -B "{py_script}" "$@"\n',
        encoding="utf-8",
        newline="\n",
    )
    wrapper.chmod(0o755)
    return wrapper


class TestVerificationEngines(unittest.TestCase):
    def test_parse_engine_args(self) -> None:
        self.assertEqual(ve.parse_engine_args(["lint"]), (None, "native"))
        self.assertEqual(
            ve.parse_engine_args(["check", "--engine", "hobglobin"]),
            (None, "hobglobin"),
        )
        self.assertEqual(
            ve.parse_engine_args(
                ["check", "--project", "hobglobin", "--engine", "shadow"]
            ),
            ("hobglobin", "shadow"),
        )
        self.assertEqual(
            ve.parse_engine_args(["lint", "--engine", "hobglobin", "--project", "."]),
            (".", "hobglobin"),
        )
        with self.assertRaises(ValueError):
            ve.parse_engine_args(["check", "--engine", "invalid"])
        with self.assertRaises(ValueError):
            ve.parse_engine_args(["check", "--unknown"])

    def test_explicit_hobglobin_fails_when_missing_no_silent_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
            ctx = {"kind": "workspace", "projects": []}
            checks = {
                ".": {
                    "lint": [["$PYTHON", "-c", "print('ok')"]],
                    "types": [["$PYTHON", "-c", "print('ok')"]],
                    "test": [["$PYTHON", "-c", "print('ok')"]],
                }
            }
            rep = ve.run_verification(
                root,
                ctx,
                "lint",
                engine="hobglobin",
                checks_override=checks,
                hobglobin_bin=root / "nonexistent-hobglobin",
            )
            self.assertEqual(rep["engine"], "hobglobin")
            self.assertEqual(rep["status"], "unavailable")
            self.assertEqual(rep["code"], 2)

    def test_hobglobin_failure_never_falls_back_to_native(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
            fake_hob = _make_fake_hobglobin(root, exit_code=1, status="failed")
            ctx = {"kind": "workspace", "projects": []}
            checks = {
                ".": {
                    "lint": [["$PYTHON", "-c", "print('native passes')"]],
                    "types": [["$PYTHON", "-c", "print('ok')"]],
                    "test": [["$PYTHON", "-c", "print('ok')"]],
                }
            }
            rep = ve.run_verification(
                root,
                ctx,
                "lint",
                engine="hobglobin",
                checks_override=checks,
                hobglobin_bin=fake_hob,
            )
            self.assertEqual(rep["engine"], "hobglobin")
            self.assertEqual(rep["status"], "failed")
            self.assertEqual(rep["code"], 1)

    def test_shadow_mode_agreement_and_discrepancy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
            ctx = {"kind": "workspace", "projects": []}
            passing_checks = {
                ".": {
                    "lint": [["$PYTHON", "-c", "print('ok')"]],
                    "types": [["$PYTHON", "-c", "print('ok')"]],
                    "test": [["$PYTHON", "-c", "print('ok')"]],
                }
            }
            pass_hob = _make_fake_hobglobin(root, exit_code=0, status="passed")
            rep_ok = ve.run_verification(
                root,
                ctx,
                "lint",
                engine="shadow",
                checks_override=passing_checks,
                hobglobin_bin=pass_hob,
            )
            self.assertEqual(rep_ok["engine"], "shadow")
            self.assertEqual(rep_ok["status"], "passed")
            self.assertTrue(rep_ok["shadow_match"])

            fail_dir = root / "fail_bin"
            fail_dir.mkdir()
            fail_hob = _make_fake_hobglobin(fail_dir, exit_code=1, status="failed")
            rep_diff = ve.run_verification(
                root,
                ctx,
                "lint",
                engine="shadow",
                checks_override=passing_checks,
                hobglobin_bin=fail_hob,
            )
            self.assertEqual(rep_diff["engine"], "shadow")
            self.assertEqual(rep_diff["status"], "failed")
            self.assertFalse(rep_diff["shadow_match"])
            self.assertEqual(rep_diff["native_status"], "passed")
            self.assertEqual(rep_diff["hobglobin_status"], "failed")

    def test_native_mode_seeded_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
            ctx = {"kind": "workspace", "projects": []}
            failing_checks = {
                ".": {
                    "lint": [["$PYTHON", "-c", "import sys; sys.exit(1)"]],
                    "types": [["$PYTHON", "-c", "print('ok')"]],
                    "test": [["$PYTHON", "-c", "print('ok')"]],
                }
            }
            rep = ve.run_verification(
                root, ctx, "lint", engine="native", checks_override=failing_checks
            )
            self.assertEqual(rep["engine"], "native")
            self.assertEqual(rep["status"], "failed")
            self.assertEqual(rep["code"], 1)


if __name__ == "__main__":
    unittest.main()
