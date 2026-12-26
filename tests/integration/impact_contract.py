"""Run only in a disposable Git fixture."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from impact import inspect

with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root).decode().strip()

    git("init", "-q")
    src = root / "scripts"
    src.mkdir()
    for name, text in {
        "task_state": "",
        "caller": "import task_state",
        "other": "import caller",
    }.items():
        (src / (name + ".py")).write_text(text)
    git("add", "scripts")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "sample",
    )
    base = git("rev-parse", "HEAD")
    (src / "task_state.py").write_text("# change")
    result = inspect(root, "impact", base)
    assert result["consumers"] == ["scripts/caller.py", "scripts/other.py"]
    assert result["selection"] == ["phase probe", "full"]
    git("mv", "scripts/caller.py", "scripts/moved.py")
    (root / "unknown").touch()
    result = inspect(root, "impact")
    assert result["files"] == [
        "scripts/caller.py",
        "scripts/moved.py",
        "scripts/task_state.py",
        "unknown",
    ]
    assert result["selection"] == ["full"]
    assert "uncertainty" in inspect(root, "impact", "0" * 40)
