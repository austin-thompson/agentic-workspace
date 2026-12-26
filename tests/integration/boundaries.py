"""Keep ../../scripts/task_state.py independent of ws."""

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from debt import exceptions
from task_state import PHASE_ID, TASK_ID


def violations(text):
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module] if node.module else [a.name for a in node.names]
        else:
            continue
        for module in modules:
            if set(module.split(".")) & {"ws", "checkpoint", "cli_help"}:
                yield f"imports:scripts/task_state.py:{module}", node.lineno


def compare(found, allowed):
    return {
        "new": sorted(set(found) - allowed),
        "resolved": sorted(allowed - set(found)),
    }


class Boundaries(unittest.TestCase):
    def test_replacement_and_recurrence(self):
        previous = set(dict(violations("import ws")))
        changed = set(dict(violations("import checkpoint")))
        self.assertEqual(
            compare(changed, previous),
            {
                "new": ["imports:scripts/task_state.py:checkpoint"],
                "resolved": ["imports:scripts/task_state.py:ws"],
            },
        )
        self.assertEqual(compare(set(), previous)["resolved"], sorted(previous))
        self.assertEqual(compare(previous, set())["new"], sorted(previous))

    def test_phase_numbers_are_canonical(self):
        for n in (0, 1, 8, 10, 99, 100, 1000000):
            for suffix in ("000", "123", "999"):
                for grammar in (PHASE_ID, TASK_ID):
                    self.assertTrue(grammar.fullmatch(f"P{n}-{suffix}"))
                    self.assertFalse(grammar.fullmatch(f"P0{n}-{suffix}"))
                    self.assertFalse(grammar.fullmatch(f"P{n}-{suffix}0"))

    def test_dependencies(self):
        source = Path(__file__).resolve().parent / "../../scripts/task_state.py"
        found = dict(violations(source.read_text(encoding="utf8")))
        allowed = {row["id"] for row in exceptions(ROOT)}
        self.assertEqual(
            compare(found, allowed),
            {"new": [], "resolved": []},
            f"Import lines {found}",
        )
        self.assertTrue(list(violations("from ws import example")))


if __name__ == "__main__":
    unittest.main()
