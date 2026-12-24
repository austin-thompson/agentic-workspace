"""Keep ../../scripts/task_state.py independent of ws."""
import ast
from pathlib import Path
import unittest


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
                yield f"{node.lineno} forbidden import {module}"


class Boundaries(unittest.TestCase):
    def test_dependencies(self):
        source = Path(__file__).resolve().parent / "../../scripts/task_state.py"
        self.assertEqual(list(violations(source.read_text(encoding="utf8"))), [], source.name)
        self.assertTrue(list(violations("from ws import example")))


if __name__ == "__main__":
    unittest.main()
