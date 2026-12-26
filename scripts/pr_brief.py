"""Generate concise, human-friendly 1-screen PR Briefs for non-trivial PRs."""

from pathlib import Path
from typing import Any

from ws_io import git_run

_HIGH_RISK_PREFIXES = (
    ".github/",
    "config/",
    "AGENTS.md",
    "scripts/contracts.py",
    "scripts/delegation.py",
    "scripts/delivery.py",
    "scripts/recovery.py",
    "scripts/task_state.py",
)
_MEDIUM_RISK_PREFIXES = ("scripts/", "workflows/", ".agents/skills/", "docs/")


def _risk_tier(path: str) -> tuple[int, str]:
    normalized = path.replace("\\", "/")
    if any(
        normalized == prefix or normalized.startswith(prefix)
        for prefix in _HIGH_RISK_PREFIXES
    ):
        return (0, "high")
    if any(normalized.startswith(prefix) for prefix in _MEDIUM_RISK_PREFIXES):
        return (1, "medium")
    return (2, "low")


def should_generate_brief(changed_files: list[str]) -> bool:
    """Trigger only on non-trivial PRs (>3 files or touching governance/CI/contracts)."""
    if len(changed_files) > 3:
        return True
    return any(_risk_tier(path)[1] == "high" for path in changed_files)


def rank_files_by_risk(changed_files: list[str]) -> list[tuple[str, str]]:
    """Order changed files by risk tier (high -> medium -> low) instead of alphabetically."""
    ranked = sorted(
        ((path.replace("\\", "/"), *_risk_tier(path)) for path in changed_files),
        key=lambda row: (row[1], row[0]),
    )
    return [(path, tier) for path, _, tier in ranked]


def render_pr_brief(
    *,
    title: str,
    summary_bullets: list[str],
    changed_files: list[str],
    checks: list[dict[str, Any]] | None = None,
    risks: list[str] | None = None,
) -> str:
    """Render a compact 1-screen Markdown PR Brief with terminal-friendly table spacing."""
    ranked = rank_files_by_risk(changed_files)
    lines = [f"## PR Brief — {title}", "", "### What changed & why"]
    for bullet in summary_bullets[:4]:
        lines.append(f"- {bullet.strip()}")

    lines.extend(
        ["", "### Review order by risk", "", "| Risk | File |", "| --- | --- |"]
    )
    for idx, (path, tier) in enumerate(ranked):
        if idx > 0:
            lines.append("| | |")
        lines.append(f"| **{tier}** | `{path}` |")

    if checks:
        lines.extend(
            ["", "### Verification", "", "| Check | Status |", "| --- | --- |"]
        )
        for idx, item in enumerate(checks):
            if idx > 0:
                lines.append("| | |")
            name = str(item.get("name") or item.get("check") or "check")
            status = str(item.get("status") or "unknown")
            lines.append(f"| `{name}` | {status} |")

    if risks:
        lines.extend(["", "### Remaining risk"])
        for risk in risks:
            lines.append(f"- {risk.strip()}")
    return "\n".join(lines) + "\n"


def build_branch_brief(
    repo: Path,
    base_ref: str = "origin/main",
    checks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Collect branch diff metadata and render a risk-ranked PR Brief."""
    diff = git_run(repo, "diff", "--name-only", f"{base_ref}...HEAD")
    if diff.returncode != 0:
        raise ValueError(
            (diff.stderr or diff.stdout).strip() or f"Unable to diff against {base_ref}"
        )
    changed = [line.strip() for line in diff.stdout.splitlines() if line.strip()]
    branch = git_run(
        repo, "rev-parse", "--abbrev-ref", "HEAD", check=True
    ).stdout.strip()
    markdown = render_pr_brief(
        title=branch,
        summary_bullets=[
            f"Branch `{branch}` against `{base_ref}` ({len(changed)} files)"
        ],
        changed_files=changed,
        checks=checks,
    )
    return {
        "base": base_ref,
        "branch": branch,
        "recommended": should_generate_brief(changed),
        "ranked_files": [
            {"path": path, "risk": risk} for path, risk in rank_files_by_risk(changed)
        ],
        "markdown": markdown,
    }
