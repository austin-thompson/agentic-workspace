"""Verify scripts/bootstrap.py offline default, URL derivation and opt-in --clone."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from bootstrap import derive_clone_url

ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_ALLOW_PROTOCOL": "file",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def require(cond: bool, message: str) -> None:
    if not cond:
        raise SystemExit(f"FAIL {message}")


def run(
    cwd: Path, *cmd: str, expect_ok: bool = True
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=ENV,
        capture_output=True,
        text=True,
        encoding="utf8",
        errors="replace",
        check=False,
    )
    if (proc.returncode == 0) != expect_ok:
        raise SystemExit(
            f"FAIL unexpected exit {proc.returncode} for {cmd}: "
            f"stdout={proc.stdout!r} stderr={proc.stderr!r}"
        )
    return proc


def test_url_derivation() -> None:
    cases = [
        (
            "git@github.com:owner/agentic-workspace.git",
            "agentdash",
            "git@github.com:owner/agentdash.git",
        ),
        (
            "git@github.com:owner/agentic-workspace",
            "agentdash",
            "git@github.com:owner/agentdash",
        ),
        (
            "git@gitlab.com:group/sub/agentic-workspace.git",
            "switchboard",
            "git@gitlab.com:group/sub/switchboard.git",
        ),
        (
            "https://github.com/owner/agentic-workspace.git",
            "agentdash",
            "https://github.com/owner/agentdash.git",
        ),
        (
            "https://github.com/owner/agentic-workspace",
            "osrs-market-suite",
            "https://github.com/owner/osrs-market-suite",
        ),
        (
            "ssh://git@github.com/owner/agentic-workspace.git",
            "agentdash",
            "ssh://git@github.com/owner/agentdash.git",
        ),
        (
            "file:///tmp/remotes/agentic-workspace.git",
            "agentdash",
            "file:///tmp/remotes/agentdash.git",
        ),
    ]
    for origin, name, expected in cases:
        actual = derive_clone_url(origin, name)
        require(
            actual == expected,
            f"derive_clone_url({origin!r}, {name!r}) = {actual!r} != {expected!r}",
        )

    local_origin = str(Path("/tmp/remotes/agentic-workspace.git"))
    require(
        derive_clone_url(local_origin, "alpha") == str(Path("/tmp/remotes/alpha.git")),
        "local path with .git suffix failed",
    )
    local_no_git = str(Path("/tmp/remotes/agentic-workspace"))
    require(
        derive_clone_url(local_no_git, "alpha") == str(Path("/tmp/remotes/alpha")),
        "local path without .git suffix failed",
    )

    bad_cases = [
        ("", "alpha"),
        ("-evil", "alpha"),
        ("not-a-url", "alpha"),
        ("https://github.com/only-repo.git", "alpha"),
        ("git@github.com:only-repo.git", "alpha"),
        ("https://github.com/owner/repo.git?token=x", "alpha"),
        ("https:///owner/repo.git", "alpha"),
        ("https://github.com/owner/repo.git", "../escape"),
        ("https://github.com/owner/repo.git", ".hidden"),
        ("https://github.com/owner/repo.git", ""),
    ]
    for origin, name in bad_cases:
        try:
            got = derive_clone_url(origin, name)
        except ValueError:
            continue
        raise SystemExit(
            f"FAIL expected ValueError for ({origin!r}, {name!r}), got {got!r}"
        )


def init_remote_repo(remotes_dir: Path, name: str) -> Path:
    repo = remotes_dir / f"{name}.git"
    repo.mkdir()
    run(repo, "git", "init", "-q", "-b", "main")
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf8")
    run(repo, "git", "add", "README.md")
    run(repo, "git", "commit", "-q", "-m", "init")
    return repo


def test_bootstrap_clone_end_to_end() -> None:
    with tempfile.TemporaryDirectory() as tmp_str:
        tmp = Path(tmp_str)
        remotes = tmp / "remotes"
        remotes.mkdir()
        ws_remote = init_remote_repo(remotes, "agentic-workspace")
        init_remote_repo(remotes, "alpha")
        init_remote_repo(remotes, "beta")

        ws = tmp / "workspace"
        run(tmp, "git", "clone", "-q", str(ws_remote), str(ws))
        scripts_dir = ws / "scripts"
        scripts_dir.mkdir()
        for name in ("bootstrap.py", "task_state.py", "ws_io.py"):
            shutil.copyfile(ROOT / "scripts" / name, scripts_dir / name)
        config_dir = ws / "config"
        config_dir.mkdir()
        registry = (
            "repositories:\n"
            "  - path: repo/alpha\n"
            "    remote: origin\n"
            "    default_branch: main\n"
            "  - path: repo/beta\n"
            "    remote: upstream\n"
            "    default_branch: main\n"
        )
        (config_dir / "repos.yaml").write_text(registry, encoding="utf8")

        # 1. Bare bootstrap stays strictly offline.
        run(ws, sys.executable, "-B", "scripts/bootstrap.py")
        require((ws / "repo").is_dir(), "repo/ directory missing after bare bootstrap")
        require(not (ws / "repo/alpha").exists(), "bare bootstrap cloned repo/alpha")
        require(not (ws / "repo/beta").exists(), "bare bootstrap cloned repo/beta")
        prune_root = run(ws, "git", "config", "--local", "--get", "fetch.prune")
        require(
            prune_root.stdout.strip().lower() == "true",
            "root fetch.prune not enabled",
        )

        # 2. Collision guard fails closed before cloning any repository.
        collision_dir = ws / "repo/alpha"
        collision_dir.mkdir()
        collision_file = collision_dir / "keep.txt"
        collision_file.write_text("do not overwrite\n", encoding="utf8")
        proc = run(
            ws, sys.executable, "-B", "scripts/bootstrap.py", "--clone", expect_ok=False
        )
        require(
            "non-empty" in proc.stderr,
            f"expected collision message, got {proc.stderr!r}",
        )
        require(
            collision_file.read_text(encoding="utf8") == "do not overwrite\n",
            "collision file lost",
        )
        require(
            not (ws / "repo/beta").exists(), "partial clone occurred despite collision"
        )
        shutil.rmtree(collision_dir)

        # 3. --clone restores missing repos with child fetch.prune and configured remote.
        proc = run(ws, sys.executable, "-B", "scripts/bootstrap.py", "--clone")
        require("Cloned repo/alpha" in proc.stdout, "missing Cloned repo/alpha output")
        require("Cloned repo/beta" in proc.stdout, "missing Cloned repo/beta output")
        for rel, expected_remote in (
            ("repo/alpha", "origin"),
            ("repo/beta", "upstream"),
        ):
            child = ws / rel
            require((child / ".git").is_dir(), f"{rel} not cloned")
            prune = run(child, "git", "config", "--local", "--get", "fetch.prune")
            require(
                prune.stdout.strip().lower() == "true",
                f"{rel} fetch.prune not enabled",
            )
            remote_url = run(child, "git", "remote", "get-url", expected_remote)
            require(
                bool(remote_url.stdout.strip()),
                f"{rel} missing remote {expected_remote}",
            )

        # 4. Repeat --clone is idempotent and preserves local edits and existing config.
        local_edit = ws / "repo/alpha/local.txt"
        local_edit.write_text("local work\n", encoding="utf8")
        run(ws / "repo/beta", "git", "config", "--local", "fetch.prune", "false")
        proc = run(ws, sys.executable, "-B", "scripts/bootstrap.py", "--clone")
        require(
            "Registered repositories already present." in proc.stdout,
            f"unexpected repeat output: {proc.stdout!r}",
        )
        require(
            local_edit.read_text(encoding="utf8") == "local work\n",
            "repeat clone dropped local edit",
        )
        beta_prune = run(
            ws / "repo/beta", "git", "config", "--local", "--get", "fetch.prune"
        )
        require(
            beta_prune.stdout.strip().lower() == "false",
            "repeat clone mutated existing repo config",
        )

        # 5. Missing remote fails closed without harming existing clones.
        (config_dir / "repos.yaml").write_text(
            registry
            + "  - path: repo/missing\n"
            + "    remote: origin\n"
            + "    default_branch: main\n",
            encoding="utf8",
        )
        proc = run(
            ws, sys.executable, "-B", "scripts/bootstrap.py", "--clone", expect_ok=False
        )
        require(
            "Failed to clone repo/missing" in proc.stderr,
            f"unexpected error: {proc.stderr!r}",
        )
        require(
            local_edit.read_text(encoding="utf8") == "local work\n",
            "existing repo damaged on clone error",
        )

        # 6. Missing workspace origin fails closed when a repo needs cloning.
        run(ws, "git", "remote", "remove", "origin")
        proc = run(
            ws, sys.executable, "-B", "scripts/bootstrap.py", "--clone", expect_ok=False
        )
        require(
            "origin" in proc.stderr,
            f"expected missing origin error, got {proc.stderr!r}",
        )


def main() -> None:
    test_url_derivation()
    test_bootstrap_clone_end_to_end()
    print("PASS bootstrap clone contract", flush=True)


if __name__ == "__main__":
    main()
