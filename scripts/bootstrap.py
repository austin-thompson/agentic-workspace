"""Create required local workspace directories without overwriting existing files."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = (
    "repo",
    "worktrees",
    "scratch",
    "private",
    "tasks",
    "research",
    "automations",
    "knowledge/preferences",
    "knowledge/decisions",
    "knowledge/lessons",
    "knowledge/references",
)


def main():
    if not (ROOT / ".git").is_dir() or not (ROOT / "config/repos.yaml").is_file():
        print("Expected workspace clone", file=sys.stderr)
        raise SystemExit(1)
    for rel in DIRS:
        (ROOT / rel).mkdir(parents=True, exist_ok=True)
    print("Local directories ready.")


if __name__ == "__main__":
    main()
