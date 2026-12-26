"""Create required local workspace directories and enable fetch.prune without overwriting files."""

import subprocess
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


def registered_repo_paths() -> list[Path]:
    config = ROOT / "config/repos.yaml"
    paths: list[Path] = []
    for raw in config.read_text(encoding="utf8").splitlines():
        line = raw.strip()
        if line.startswith("- path:"):
            rel = line.split(":", 1)[1].strip().strip("\"'")
            if rel:
                paths.append(ROOT / rel)
    return paths


def enable_fetch_prune(repo_root: Path) -> None:
    if not (repo_root / ".git").exists():
        return
    current = subprocess.run(
        ["git", "config", "--local", "--get", "fetch.prune"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if current.returncode == 0 and current.stdout.strip().lower() == "true":
        return
    subprocess.run(
        ["git", "config", "--local", "fetch.prune", "true"],
        cwd=repo_root,
        check=True,
    )


def main():
    if not (ROOT / ".git").is_dir() or not (ROOT / "config/repos.yaml").is_file():
        print("Expected workspace clone", file=sys.stderr)
        raise SystemExit(1)
    for rel in DIRS:
        (ROOT / rel).mkdir(parents=True, exist_ok=True)
    enable_fetch_prune(ROOT)
    for repo_path in registered_repo_paths():
        enable_fetch_prune(repo_path)
    print("Local directories ready.")


if __name__ == "__main__":
    main()
