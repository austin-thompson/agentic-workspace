"""Verify workspace layout, Git boundaries, ignore rules and registered clones."""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parents[1]
ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
REQUIRED_FILES = (
    "README.md",
    "AGENTS.md",
    "knowledge/index.md",
    "config/repos.yaml",
    "scripts/bootstrap.py",
    "scripts/health_check.py",
    ".agents/skills/research/SKILL.md",
    ".agents/skills/project-bootstrap/SKILL.md",
    ".agents/skills/code-review/SKILL.md",
    ".agents/skills/session-handoff/SKILL.md",
    ".agents/skills/workspace-audit/SKILL.md",
    ".agents/skills/deliver/SKILL.md",
    ".agents/skills/simplify/SKILL.md",
    ".agents/skills/autopsy/SKILL.md",
)
REQUIRED_DIRS = (
    "tasks",
    "research",
    "automations",
    "workflows",
    "templates",
    "knowledge/preferences",
    "knowledge/decisions",
    "knowledge/lessons",
    "knowledge/references",
    "repo",
    "worktrees",
    "scratch",
    "private",
)
IGNORED_PATHS = ("repo", "worktrees", "scratch", "private", ".env", "config/local.yaml")


def fail(message) -> NoReturn:
    print(f"FAIL {message}", file=sys.stderr)
    raise SystemExit(1)


def git(cwd, *args):
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=ENV,
        capture_output=True,
        text=True,
        encoding="utf8",
        errors="replace",
        check=False,
    )


def check_root(rel):
    path = ROOT if rel == "." else ROOT / rel
    if not (path / ".git").is_dir():
        fail(f"Missing standalone clone at {rel}")
    prefix = git(path, "rev-parse", "--show-prefix")
    if prefix.returncode != 0:
        fail(f"{rel} inaccessible")
    if prefix.stdout.strip():
        fail(f"{rel} is inside another repository")
    if git(path, "rev-parse", "--verify", "HEAD").returncode != 0:
        fail(f"{rel} HEAD")


def main():
    check_root(".")
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        if not path.is_file() or path.stat().st_size == 0:
            fail(f"{rel} missing or empty")
    for rel in REQUIRED_DIRS:
        if not (ROOT / rel).is_dir():
            fail(f"Missing {rel}")
    for rel in IGNORED_PATHS:
        if git(ROOT, "check-ignore", "-q", rel).returncode != 0:
            fail(f"{rel} exposed")
    tracked = git(ROOT, "ls-files", "--", *IGNORED_PATHS)
    if tracked.returncode != 0 or tracked.stdout.strip():
        fail("Local files already tracked")

    rows = (ROOT / "config/repos.yaml").read_text(encoding="utf8").splitlines()
    if not rows or rows[0] != "repositories:" or len(rows) <= 1:
        fail("Registry header or entries")
    for i in range(1, len(rows), 3):
        m_path = re.fullmatch(r"  - path: (repo/[a-zA-Z0-9_][-a-zA-Z0-9._]*)", rows[i])
        if not m_path:
            fail("Registry path")
        project = m_path.group(1)
        m_remote = (
            re.fullmatch(r"    remote: ([a-zA-Z0-9_][-a-zA-Z0-9._]*)", rows[i + 1])
            if i + 1 < len(rows)
            else None
        )
        if not m_remote:
            fail("Registry remote")
        remote = m_remote.group(1)
        m_branch = (
            re.fullmatch(
                r"    default_branch: ([a-zA-Z0-9_][-a-zA-Z0-9._/]*)", rows[i + 2]
            )
            if i + 2 < len(rows)
            else None
        )
        if not m_branch:
            fail("Registry branch")
        branch = m_branch.group(1)
        if (
            git(ROOT, "check-ref-format", f"refs/remotes/{remote}/{branch}").returncode
            != 0
        ):
            fail("Invalid tracking ref")
        check_root(project)
        if git(ROOT / project, "remote", "get-url", remote).returncode != 0:
            fail(f"{project} remote")
        if (
            git(
                ROOT / project,
                "show-ref",
                "--verify",
                "--quiet",
                f"refs/remotes/{remote}/{branch}",
            ).returncode
            != 0
        ):
            fail(f"{project} missing {remote}/{branch}")
        print(f"OK {project} ({remote}/{branch})")
    print("OK workspace layout and Git boundaries")


if __name__ == "__main__":
    main()
