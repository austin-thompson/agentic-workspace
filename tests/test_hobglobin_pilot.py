"""Unit tests for the Hobglobin Level 2 instrumented pilot launcher."""

from __future__ import annotations

import json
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

    def test_resolve_pilot_config_prefers_local_toml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            local = root / "hobglobin.toml"
            local.write_text("[project]\nname = 'demo'\n", encoding="utf-8")
            argv, cfg = hp.resolve_pilot_config(root, root, ["check", "--jobs", "4"])
            self.assertEqual(argv, ["check", "--jobs", "4"])
            self.assertEqual(cfg, local.resolve())

    def test_resolve_pilot_config_preserves_explicit_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            explicit = root / "custom.toml"
            argv, cfg = hp.resolve_pilot_config(
                root, root, ["check", "--config", str(explicit)]
            )
            self.assertEqual(argv, ["check", "--config", str(explicit)])
            self.assertEqual(cfg, explicit.resolve())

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
