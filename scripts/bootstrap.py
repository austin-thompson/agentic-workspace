"""Create local workspace directories, configure fetch.prune and optionally clone missing registered repos."""

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from task_state import load_registry
from ws_io import git_run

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
_REPO_NAME = re.compile(r"[a-zA-Z0-9_][-a-zA-Z0-9._]*", re.ASCII)
_SCP_ORIGIN = re.compile(r"([^/:@\s]+@[^/:@\s]+):(.+)")


def enable_fetch_prune(repo_root: Path) -> None:
    if not (repo_root / ".git").exists():
        return
    current = git_run(
        repo_root, "config", "--local", "--get", "fetch.prune", no_optional_locks=False
    )
    if current.returncode == 0 and current.stdout.strip().lower() == "true":
        return
    git_run(
        repo_root,
        "config",
        "--local",
        "fetch.prune",
        "true",
        no_optional_locks=False,
        check=True,
    )


def install_git_hooks(repo_root: Path) -> None:
    """Point repository-local core.hooksPath at version-controlled .githooks."""
    hooks_dir = repo_root / ".githooks"
    if not (repo_root / ".git").exists() or not hooks_dir.is_dir():
        raise ValueError("Missing .git or .githooks directory in repository root")
    current = git_run(
        repo_root,
        "config",
        "--local",
        "--get",
        "core.hooksPath",
        no_optional_locks=False,
    )
    if current.returncode == 0 and current.stdout.strip() == ".githooks":
        return
    git_run(
        repo_root,
        "config",
        "--local",
        "core.hooksPath",
        ".githooks",
        no_optional_locks=False,
        check=True,
    )


def _replace_repo_segment(path: str, repo_name: str, origin: str) -> str:
    parent, sep, leaf = path.rstrip("/").rpartition("/")
    if not sep or not parent or not leaf:
        raise ValueError(
            f"Cannot derive sibling repository URL from origin URL: {origin!r}"
        )
    suffix = ".git" if leaf.endswith(".git") else ""
    return f"{parent}/{repo_name}{suffix}"


def derive_clone_url(origin_url: str, repo_name: str) -> str:
    """Derive a sibling repository clone URL from the workspace origin URL."""
    url = origin_url.strip()
    if not url or url.startswith("-"):
        raise ValueError(f"Invalid workspace origin URL: {origin_url!r}")
    if repo_name in (".", "..") or not _REPO_NAME.fullmatch(repo_name):
        raise ValueError(f"Invalid repository name: {repo_name!r}")

    if "://" in url:
        parsed = urlsplit(url)
        if parsed.query or parsed.fragment:
            raise ValueError(f"Unsupported query or fragment in origin URL: {url!r}")
        if parsed.scheme != "file" and not parsed.netloc:
            raise ValueError(f"Missing host in origin URL: {url!r}")
        new_path = _replace_repo_segment(parsed.path, repo_name, url)
        return urlunsplit((parsed.scheme, parsed.netloc, new_path, "", ""))

    scp = _SCP_ORIGIN.fullmatch(url)
    if scp:
        new_path = _replace_repo_segment(scp.group(2), repo_name, url)
        return f"{scp.group(1)}:{new_path}"

    if "/" not in url and "\\" not in url:
        raise ValueError(
            f"Cannot derive sibling repository URL from origin URL: {url!r}"
        )
    local_path = Path(url.rstrip("/\\"))
    if not local_path.name or local_path.parent == local_path:
        raise ValueError(
            f"Cannot derive sibling repository URL from origin URL: {url!r}"
        )
    suffix = ".git" if local_path.name.endswith(".git") else ""
    return str(local_path.parent / f"{repo_name}{suffix}")


def workspace_origin(root: Path) -> str:
    proc = git_run(root, "remote", "get-url", "origin")
    if proc.returncode != 0 or not proc.stdout.strip():
        raise ValueError("Workspace remote 'origin' is not configured")
    return proc.stdout.strip()


def clone_missing_repos(root: Path) -> list[str]:
    """Clone missing registered repositories derived from workspace origin."""
    entries = load_registry(root, strict=True)
    missing: list[tuple[str, str, Path]] = []
    for rel, remote, _branch in entries:
        dest = root / rel
        if dest.is_symlink() or dest.parent.is_symlink():
            raise ValueError(f"Refusing to use symlink destination: {rel}")
        if (dest / ".git").exists():
            continue
        if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
            raise ValueError(f"Refusing to clone into non-empty path: {rel}")
        missing.append((rel, remote, dest))

    if not missing:
        return []

    origin = workspace_origin(root)
    plan = [
        (rel, remote, dest, derive_clone_url(origin, dest.name))
        for rel, remote, dest in missing
    ]

    cloned: list[str] = []
    for rel, remote, dest, url in plan:
        dest.parent.mkdir(parents=True, exist_ok=True)
        proc = git_run(
            root,
            "clone",
            "--origin",
            remote,
            "--",
            url,
            str(dest),
            no_optional_locks=False,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(f"Failed to clone {rel} from {url}: {detail}")
        enable_fetch_prune(dest)
        cloned.append(rel)
    return cloned


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--clone",
        action="store_true",
        help=(
            "Clone missing registered repos from config/repos.yaml "
            "using workspace origin"
        ),
    )
    parser.add_argument(
        "--install-hooks",
        action="store_true",
        help="Configure repository-local core.hooksPath=.githooks (no global Git changes)",
    )
    args = parser.parse_args(argv)

    if not (ROOT / ".git").is_dir() or not (ROOT / "config/repos.yaml").is_file():
        print("Expected workspace clone", file=sys.stderr)
        raise SystemExit(1)
    for rel in DIRS:
        (ROOT / rel).mkdir(parents=True, exist_ok=True)
    enable_fetch_prune(ROOT)
    if args.install_hooks:
        try:
            install_git_hooks(ROOT)
        except ValueError as error:
            print(str(error), file=sys.stderr)
            raise SystemExit(1) from error
        print("Installed repository-local Git hooks (.githooks).")
    if args.clone:
        try:
            cloned = clone_missing_repos(ROOT)
        except (ValueError, RuntimeError) as error:
            print(str(error), file=sys.stderr)
            raise SystemExit(1) from error
        for rel in cloned:
            print(f"Cloned {rel}")
        if not cloned:
            print("Registered repositories already present.")
    print("Local directories ready.")


if __name__ == "__main__":
    main()
