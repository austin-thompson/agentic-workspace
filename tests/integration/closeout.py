"""Exercise advisory findings against a disposable local remote."""

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from housekeeping import merged_prs, remote_check, tag_warnings, task_findings

with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp)

    def git(*args):
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=test@example.org",
                *args,
            ],
            cwd=repo,
            check=True,
        )

    git("init", "-q", "-b", "main")
    git("commit", "-qm", "Merge pull request #12 from fixture/test", "--allow-empty")
    git("remote", "add", "origin", "https://github.com/example/demo.git")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("update-ref", "refs/remotes/origin/gone", "HEAD")
    merged = merged_prs(repo, "origin", "main")
    task: dict[str, object] = {
        "id": "P7-999",
        "warnings": [],
        "stage": "ready",
        "outcome": "active",
        "acceptance": None,
        "pending_approval": "",
        "evidence": "https://github.com/example/demo/pull/12",
    }
    assert any("merged PR #12" in s for s in task_findings(task, merged))
    assert not list(
        task_findings(dict(task, evidence=str(task["evidence"]) + "3"), merged)
    )
    assert not list(task_findings(dict(task, pending_approval="wait"), merged))
    assert list(
        task_findings(dict(task, stage="verified", outcome="delivered"), merged)
    )
    assert not list(
        task_findings(dict(task, stage="accepted", outcome="delivered"), merged)
    )
    git("remote", "set-url", "origin", str(repo))
    assert remote_check(repo, "origin", "main")["missing_merged"] == ["gone"]
    git("commit", "-qm", "new default tip", "--allow-empty")
    assert remote_check(repo, "origin", "main")["missing_merged"] == []
    git("tag", "-a", "v1.0.0", "-m", "annotated release")
    assert list(tag_warnings(repo, ["v1.0.0"])) == []
    git("tag", "v1.0.1")
    assert any(
        "Lightweight release tag(s) at HEAD: v1.0.1" in s
        for s in tag_warnings(repo, ["v1.0.0", "v1.0.1"])
    )
