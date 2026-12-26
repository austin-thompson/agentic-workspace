"""Exercise starter scripts in a new repository outside the workspace."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run(*cmd, success=True):
    proc = subprocess.run(cmd, cwd=repo, capture_output=True, check=False)
    if (proc.returncode == 0) != success:
        raise SystemExit(
            f"Unexpected exit {proc.returncode} for {cmd[0]}: {proc.stderr!r}"
        )
    return proc.stdout


with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp) / "standalone project"
    repo.mkdir()
    bash = os.environ.get("WORKSPACE_BASH", "bash")
    starter = [
        sys.executable,
        "-B",
        str(Path("scripts/project_bootstrap.py").resolve()),
        str(repo),
    ]
    run(*starter, "python", success=False)
    run("git", "init", "-q")
    bash_probe = subprocess.run(
        [bash, "-c", "exit 0"], capture_output=True, check=False
    )
    has_bash = bash_probe.returncode == 0
    for profile in ("go", "rust", "python"):
        run(*starter, profile)
        if has_bash:
            run(bash, "-n", "verify.sh")
        target = repo / "verify.sh"
        before = target.read_bytes()
        run(*starter, profile)
        if target.read_bytes() != before:
            raise SystemExit("Repeat changed the generated file")
        if profile != "python":
            target.unlink()
    if has_bash:
        run(bash, "verify.sh", success=False)
        sample = repo / "test_sample.py"
        sample.write_text(
            "import unittest\nclass Demo(unittest.TestCase):\n"
            "    def test_answer(self): self.assertEqual(6 * 7, 41)\n"
        )
        run(bash, "verify.sh", success=False)
        sample.write_text(sample.read_text().replace("41", "42"))
        run(bash, "verify.sh")
    else:
        print("SKIP verify.sh execution (bash unavailable)", flush=True)
    local = before + b"# local edit\n"
    target.write_bytes(local)
    run(*starter, "python", success=False)
    if target.read_bytes() != local:
        raise SystemExit("Lost local edits")
