"""Verify two trusted workspace branch tips without modifying either source."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from task_state import SHA40


def combine(root, base, left, right):
    revisions = (base, left, right)
    if not all(SHA40.fullmatch(rev) for rev in revisions):
        raise ValueError("Supply three full commit hashes")
    if len(set(revisions)) != 3:
        raise ValueError("Expected independent writer commits")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="file",
        GIT_OPTIONAL_LOCKS="0",
    )
    with tempfile.TemporaryDirectory(prefix="ws-combine-") as temp:
        clone = Path(temp) / "candidate"
        subprocess.run(
            [
                "git",
                "clone",
                "--no-local",
                "--no-checkout",
                "--no-tags",
                "--quiet",
                str(root),
                str(clone),
            ],
            env=env,
            check=True,
        )

        def git(*args):
            return subprocess.run(
                ["git", *args],
                env=env,
                cwd=clone,
                check=True,
                stdout=subprocess.PIPE,
                text=True,
            ).stdout.strip()

        if git("merge-base", "--all", left, right) != base:
            raise ValueError("Writer tips must share exactly the specified merge base")
        git("checkout", "-q", "--detach", left)
        try:
            git(
                "-c",
                "user.name=Workspace",
                "-c",
                "user.email=fixture@example.invalid",
                "merge",
                "--no-commit",
                "--no-ff",
                right,
            )
        except subprocess.CalledProcessError as error:
            print(error.stdout)
            raise
        tree = git("write-tree")
        verify = subprocess.run(
            [sys.executable, "-B", "tests/integration/verify.py", "full"],
            cwd=clone,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf8",
            check=False,
        )
        if verify.stdout:
            print(verify.stdout, end="")
        if verify.stderr:
            print(verify.stderr, end="", file=sys.stderr)
        if verify.returncode != 0:
            raise subprocess.CalledProcessError(
                verify.returncode, verify.args, verify.stdout, verify.stderr
            )
        print("PASS combined tree", tree, "from", left, right)
        return {"tree": tree, "base": base, "left": left, "right": right}
