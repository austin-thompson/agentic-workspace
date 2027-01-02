"""Unit tests for the Hobglobin Level 2 instrumented pilot launcher."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hobglobin_pilot as hp


class TestHobglobinPilot(unittest.TestCase):
    def test_detect_flags_extracts_options(self) -> None:
        self.assertEqual(
            hp.detect_flags(["check", "--jobs", "4", "--cache"]), ["--jobs", "--cache"]
        )

    def test_estimate_tokens_nonzero(self) -> None:
        self.assertEqual(hp.estimate_tokens(""), 0)
        self.assertGreater(hp.estimate_tokens("Result: PASSED (5 passed) in 120ms"), 5)

    def test_resolve_pilot_config_prefers_local_toml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            local = root / "hobglobin.toml"
            local.write_text("[project]\nname = 'demo'\n", encoding="utf-8")
            argv, cfg = hp.resolve_pilot_config(root, root, ["check", "--jobs", "4"])
            self.assertEqual(argv, ["check", "--jobs", "4"])
            self.assertEqual(cfg, local.resolve())

    def test_resolve_pilot_config_falls_back_to_root_pilot_toml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "market"
            sub.mkdir()
            pilot = root / hp.PILOT_CONFIG_NAME
            pilot.write_text("[project]\nname = 'osrs'\n", encoding="utf-8")
            argv, cfg = hp.resolve_pilot_config(sub, root, ["check", "--jobs", "4"])
            self.assertEqual(argv, ["check", "--config", str(pilot), "--jobs", "4"])
            self.assertEqual(cfg, pilot.resolve())

    def test_resolve_pilot_config_preserves_explicit_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            explicit = root / "custom.toml"
            argv, cfg = hp.resolve_pilot_config(
                root, root, ["check", "--config", str(explicit)]
            )
            self.assertEqual(argv, ["check", "--config", str(explicit)])
            self.assertEqual(cfg, explicit.resolve())

    def test_extract_shadow_summary_json_and_human(self) -> None:
        ndjson = (
            '{"schema":1,"status":"passed"}\n'
            '{"predicted_checks":2,"actual_checks":3,"predicted_failures":0,"actual_failures":1,"missed_regressions":1,"policy_safe":false}\n'
        )
        sh_j = hp.extract_shadow_summary(ndjson, is_json=True)
        self.assertEqual(sh_j["missed_regressions"], 1)
        self.assertFalse(sh_j["policy_safe"])

        human = (
            "Shadow comparison (UNSAFE):\n"
            "  Predicted checks:   2 / 3\n"
            "  Missed regressions: 1\n"
        )
        sh_h = hp.extract_shadow_summary(human, is_json=False)
        self.assertEqual(sh_h["missed_regressions"], 1)
        self.assertFalse(sh_h["policy_safe"])

    def test_ensure_git_info_exclude_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
            self.assertTrue(
                hp.ensure_git_info_exclude(root, [hp.PILOT_CONFIG_NAME, ".hobglobin/"])
            )
            self.assertTrue(
                hp.ensure_git_info_exclude(root, [hp.PILOT_CONFIG_NAME, ".hobglobin/"])
            )
            content = (root / ".git" / "info" / "exclude").read_text(encoding="utf-8")
            self.assertEqual(content.count(hp.PILOT_CONFIG_NAME), 1)
            self.assertEqual(content.count(".hobglobin/"), 1)

    def test_append_and_load_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "invocations.jsonl"
            hp.append_jsonl(log, {"repo": "hobglobin", "wall_ms": 42.5, "exit_code": 0})
            rows = hp.load_jsonl(log)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["repo"], "hobglobin")
            self.assertEqual(rows[0]["wall_ms"], 42.5)

    def test_extract_report_summary_reads_fresh_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "hobglobin.toml"
            cfg.write_text("", encoding="utf-8")
            logs = root / ".hobglobin" / "logs"
            logs.mkdir(parents=True)
            (logs / "last-report.json").write_text(
                json.dumps(
                    {
                        "status": "passed",
                        "passed": 3,
                        "cached": 1,
                        "failed": 0,
                        "duration_ms": 12,
                    }
                ),
                encoding="utf-8",
            )
            summary = hp.extract_report_summary(cfg, 0.0)
            self.assertEqual(summary["status"], "passed")
            self.assertEqual(summary["passed"], 3)
            self.assertEqual(summary["cached"], 1)


if __name__ == "__main__":
    unittest.main()
