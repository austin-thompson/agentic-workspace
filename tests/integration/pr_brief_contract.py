"""Verify 1-screen PR Brief triggering, risk ordering, and Markdown rendering."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from pr_brief import rank_files_by_risk, render_pr_brief, should_generate_brief


def test_pr_brief_trigger_ranking_and_render() -> None:
    # Trivial 1-2 file doc/test PRs skip automatic brief generation.
    assert should_generate_brief(["tasks/P9-001.md"]) is False
    assert should_generate_brief(["tests/a.py", "tests/b.py"]) is False

    # Governance/CI/contract files or >3 files trigger the brief.
    assert should_generate_brief([".github/workflows/ci.yml"]) is True
    assert should_generate_brief(["scripts/delegation.py"]) is True
    assert should_generate_brief(["a.md", "b.md", "c.md", "d.md"]) is True

    files = [
        "tests/integration/verify.py",
        "scripts/ws.py",
        "AGENTS.md",
        ".github/workflows/ci.yml",
        "tasks/P9-009.md",
    ]
    ranked = rank_files_by_risk(files)
    assert [tier for _, tier in ranked] == ["high", "high", "medium", "low", "low"]
    assert ranked[0][0] == ".github/workflows/ci.yml"
    assert ranked[1][0] == "AGENTS.md"

    brief = render_pr_brief(
        title="Harden CI and delegation",
        summary_bullets=["Unify CI with ws lint/types", "Add delegation checks"],
        changed_files=files,
        checks=[
            {"name": "ws lint", "status": "passed"},
            {"name": "ws types", "status": "passed"},
        ],
        risks=["Live provider calls remain disabled"],
    )
    for expected in (
        "## PR Brief — Harden CI and delegation",
        "### Review order by risk",
        "| **high** | `.github/workflows/ci.yml` |",
        "| | |",
        "### Verification",
        "| `ws lint` | passed |",
        "### Remaining risk",
    ):
        assert expected in brief, f"Missing expected section/line: {expected}"

    no_checks = render_pr_brief(
        title="No checks yet",
        summary_bullets=["Draft branch"],
        changed_files=files,
    )
    assert "### Verification" not in no_checks


if __name__ == "__main__":
    test_pr_brief_trigger_ranking_and_render()
    print("PASS 1-screen PR Brief trigger, risk ranking and rendering", flush=True)
