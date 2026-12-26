"""Verify Phase 9.8 merge interruption recovery (before and after simulated merge)."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from delegation import DelegationGrant
from delivery import deliver_flow
from recovery import recover_after_interruption
from visibility import EventReplayLedger


def git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf8",
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(f"FAIL git {args}: {proc.stdout}{proc.stderr}")
    return proc.stdout.strip()


def make_repo(tmp: Path, name: str) -> tuple[Path, Path]:
    bare = tmp / f"{name}-origin.git"
    work = tmp / f"{name}-work"
    git(tmp, "init", "-q", "--bare", "-b", "main", str(bare))
    git(tmp, "clone", "-q", str(bare), str(work))
    git(work, "config", "user.name", "Fixture")
    git(work, "config", "user.email", "fixture@example.invalid")
    (work / "README.md").write_text("# Fixture\n", encoding="utf8")
    git(work, "add", "README.md")
    git(work, "commit", "-qm", "initial")
    git(work, "push", "-q", "-u", "origin", "main")
    return bare, work


def test_interruption_before_and_after_merge() -> None:
    now = "2026-12-26T12:00:00Z"
    passing = [{"check": "test", "status": "passed", "code": 0, "command": ["pytest"]}]
    grant_push = DelegationGrant(
        instruction_id="owner-push",
        repositories=("repo/demo",),
        tasks=("P9-008",),
        stop_point="push",
        expires_at="2026-12-26T18:00:00Z",
    )
    grant_merge = DelegationGrant(
        instruction_id="owner-merge",
        repositories=("repo/demo",),
        tasks=("P9-008",),
        stop_point="merge",
        expires_at="2026-12-26T18:00:00Z",
    )

    with TemporaryDirectory() as tmp_str:
        tmp = Path(tmp_str).resolve()

        # Case A: Interruption BEFORE merge — branch pushed, remote main untouched.
        bare_a, work_a = make_repo(tmp, "before-merge")
        git(work_a, "checkout", "-q", "-b", "feat/pre-crash")
        (work_a / "a.txt").write_text("before merge\n", encoding="utf8")
        pushed = deliver_flow(
            work_a,
            grant=grant_push,
            task="P9-008",
            repository="repo/demo",
            branch="feat/pre-crash",
            base_branch="main",
            commit_message="feat: before merge",
            paths=["a.txt"],
            check_results=passing,
            now=now,
        )
        head_a = pushed["head_sha"]
        ledger = EventReplayLedger(tmp / "ledger.json")
        rec_a = recover_after_interruption(
            work_a,
            branch="feat/pre-crash",
            base_branch="main",
            expected_head=head_a,
            grant=grant_merge,
            task="P9-008",
            repository="repo/demo",
            now=now,
            pr_state={
                "state": "OPEN",
                "head_sha": head_a,
                "base_branch": "main",
                "required_checks_passed": True,
            },
            review_approved=True,
            ledger=ledger,
        )
        assert (
            rec_a["recovered"] is True
            and rec_a["action"] == "completed-pre-merge-retry"
        )
        assert rec_a["merged"] is True and rec_a["pruned_branch"] is True
        assert git(bare_a, "rev-parse", "main") == rec_a["merged_sha"]

        # Case B: Interruption AFTER simulated remote merge (before local reconcile/prune).
        bare_b, work_b = make_repo(tmp, "after-merge")
        git(work_b, "checkout", "-q", "-b", "feat/post-crash")
        (work_b / "b.txt").write_text("after merge\n", encoding="utf8")
        pushed_b = deliver_flow(
            work_b,
            grant=grant_push,
            task="P9-008",
            repository="repo/demo",
            branch="feat/post-crash",
            base_branch="main",
            commit_message="feat: after merge",
            paths=["b.txt"],
            check_results=passing,
            now=now,
        )
        head_b = pushed_b["head_sha"]

        # Simulate remote PR merge happening in a separate clone, then crash before local sync.
        remote_merger = tmp / "remote-merger"
        git(tmp, "clone", "-q", str(bare_b), str(remote_merger))
        git(remote_merger, "config", "user.name", "GitHub")
        git(remote_merger, "config", "user.email", "merge@example.invalid")
        git(
            remote_merger,
            "merge",
            "--no-ff",
            "-m",
            "Remote PR merge",
            "origin/feat/post-crash",
        )
        git(remote_merger, "push", "-q", "origin", "main")
        remote_merged_sha = git(bare_b, "rev-parse", "main")

        # Recovery reconciles against actual remote revision and prevents duplicate merge.
        rec_b = recover_after_interruption(
            work_b,
            branch="feat/post-crash",
            base_branch="main",
            expected_head=head_b,
            grant=grant_merge,
            task="P9-008",
            repository="repo/demo",
            now=now,
            pr_state={
                "state": "MERGED",
                "head_sha": head_b,
                "base_branch": "main",
                "required_checks_passed": True,
            },
            review_approved=True,
        )
        assert rec_b["recovered"] is True and rec_b["action"] == "reconciled-post-merge"
        assert (
            rec_b["duplicate_merge_prevented"] is True
            and rec_b["pruned_branch"] is True
        )
        assert git(bare_b, "rev-parse", "main") == remote_merged_sha
        assert git(work_b, "rev-parse", "main") == remote_merged_sha
        assert "feat/post-crash" not in git(work_b, "branch", "--list")

        # Case C: Diverged head after interruption stops safely without merging.
        bare_c, work_c = make_repo(tmp, "diverged")
        git(work_c, "checkout", "-q", "-b", "feat/diverged")
        (work_c / "c.txt").write_text("v1\n", encoding="utf8")
        git(work_c, "add", "c.txt")
        git(work_c, "commit", "-qm", "v1")
        old_sha = git(work_c, "rev-parse", "HEAD")
        (work_c / "c.txt").write_text("v2\n", encoding="utf8")
        git(work_c, "add", "c.txt")
        git(work_c, "commit", "-qm", "v2")
        rec_c = recover_after_interruption(
            work_c,
            branch="feat/diverged",
            base_branch="main",
            expected_head=old_sha,
            grant=grant_merge,
            task="P9-008",
            repository="repo/demo",
            now=now,
            pr_state=None,
            review_approved=True,
        )
        assert rec_c["recovered"] is False and rec_c["action"] == "stop-head-diverged"
        assert git(bare_c, "rev-parse", "main") != old_sha


if __name__ == "__main__":
    test_interruption_before_and_after_merge()
    print(
        "PASS merge interruption recovery (before/after merge and diverged head)",
        flush=True,
    )
