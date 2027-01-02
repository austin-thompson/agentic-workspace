"""Unit tests for config/checks.json -> Hobglobin TOML translation (DEC-005)."""

from __future__ import annotations

import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT / "scripts"))

import hobglobin_config as hc
from native import ACTIONS, load_checks


class TestHobglobinConfig(unittest.TestCase):
    def test_workspace_projects_full_parity(self) -> None:
        catalog = load_checks(WORKSPACE_ROOT)
        for project, specs in catalog.items():
            expected_count = sum(len(specs[a]) for a in ACTIONS)
            toml_text = hc.render_hobglobin_toml(
                WORKSPACE_ROOT, project, catalog=catalog
            )
            parsed = tomllib.loads(toml_text)
            self.assertEqual(parsed["execution"]["timeout"], 120)
            self.assertEqual(parsed["execution"]["max_parallel"], 4)
            checks = parsed["checks"]
            self.assertEqual(
                len(checks), expected_count, f"parity mismatch for {project}"
            )

            # Verify every configured command argument tail is preserved in order
            expected_tails = [cmd[1:] for a in ACTIONS for cmd in specs[a]]
            actual_tails = [entry["command"][1:] for entry in checks.values()]
            self.assertEqual(actual_tails, expected_tails)

            if "cwd" in specs:
                for entry in checks.values():
                    self.assertEqual(entry["cwd"], specs["cwd"])
            else:
                for entry in checks.values():
                    self.assertNotIn("cwd", entry)

    def test_workspace_includes_shellcheck_tests_mypy_and_integration(self) -> None:
        toml_text = hc.render_hobglobin_toml(WORKSPACE_ROOT, ".")
        parsed = tomllib.loads(toml_text)
        commands = [" ".join(v["command"]) for v in parsed["checks"].values()]
        self.assertTrue(any("shellcheck" in c for c in commands))
        self.assertTrue(any("--ignore-missing-imports tests" in c for c in commands))
        self.assertTrue(any("tests/integration/verify.py full" in c for c in commands))

    def test_single_action_filter(self) -> None:
        toml_text = hc.render_hobglobin_toml(WORKSPACE_ROOT, ".", actions=("lint",))
        parsed = tomllib.loads(toml_text)
        self.assertTrue(all(name.startswith("lint_") for name in parsed["checks"]))
        self.assertEqual(
            len(parsed["checks"]), len(load_checks(WORKSPACE_ROOT)["."]["lint"])
        )

    def test_resolves_venv_and_python_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / ".venv" / ("Scripts" if os.name == "nt" else "bin")
            bin_dir.mkdir(parents=True)
            suffix = ".exe" if os.name == "nt" else ""
            fake_ruff = bin_dir / f"ruff{suffix}"
            fake_py = bin_dir / f"python{suffix}"
            fake_ruff.write_text("", encoding="utf-8")
            fake_py.write_text("", encoding="utf-8")

            catalog = {
                ".": {
                    "venv": True,
                    "lint": [["ruff", "check", "."]],
                    "types": [["mypy", "src"]],
                    "test": [["$PYTHON", "-m", "unittest"]],
                }
            }
            parsed = tomllib.loads(hc.render_hobglobin_toml(root, ".", catalog=catalog))
            checks = list(parsed["checks"].values())
            self.assertEqual(checks[0]["command"][0], str(fake_ruff).replace("\\", "/"))
            self.assertEqual(checks[2]["command"][0], str(fake_py).replace("\\", "/"))

    def test_rejects_unknown_project_and_unsafe_cwd(self) -> None:
        with self.assertRaises(KeyError):
            hc.render_hobglobin_toml(WORKSPACE_ROOT, "does-not-exist")
        with self.assertRaises(ValueError):
            hc.render_hobglobin_toml(
                WORKSPACE_ROOT,
                ".",
                catalog={
                    ".": {
                        "cwd": "../escape",
                        "lint": [["a"]],
                        "types": [["b"]],
                        "test": [["c"]],
                    }
                },
            )


if __name__ == "__main__":
    unittest.main()
