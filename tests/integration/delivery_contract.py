"""Verify Phase 9.4 delivery flows in disposable Git repositories."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from delegation import DelegationGrant
from delivery import deliver_flow, merge_verified_pr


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


def make_disposable_repo(tmp: Path, name: str) -> tuple[Path, Path]:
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


def test_local_only_and_through_merge_flows() -> None:
    now = "2026-12-26T12:00:00Z"
    passing = [{"check": "test", "status": "passed", "code": 0, "command": ["pytest"]}]

    with TemporaryDirectory() as tmp_str:
        tmp = Path(tmp_str).resolve()

        # 1. Local-only flow: commits on feature branch, never pushes or merges.
        bare1, work1 = make_disposable_repo(tmp, "local-only")
        git(work1, "checkout", "-q", "-b", "feat/local-change")
        (work1 / "feature.txt").write_text("local only\n", encoding="utf8")
        grant_local = DelegationGrant(
            instruction_id="owner-local",
            repositories=("repo/demo",),
            tasks=("P9-005",),
            stop_point="local-commit",
            expires_at="2026-12-26T18:00:00Z",
        )
        res_local = deliver_flow(
            work1,
            grant=grant_local,
            task="P9-005",
            repository="repo/demo",
            branch="feat/local-change",
            base_branch="main",
            commit_message="feat: local only change",
            paths=["feature.txt"],
            check_results=passing,
            now=now,
        )
        assert res_local["status"] == "completed"
        assert res_local["stopped_at"] == "local-commit"
        assert res_local["pushed"] is False and res_local["merged"] is False
        assert "feat/local-change" not in git(bare1, "branch", "--list")

        # 2. Through-merge flow: commits, pushes, verifies PR + checks + review, merges & prunes.
        bare2, work2 = make_disposable_repo(tmp, "through-merge")
        git(work2, "checkout", "-q", "-b", "feat/merge-me")
        (work2 / "feature.txt").write_text("merge me\n", encoding="utf8")
        grant_merge = DelegationGrant(
            instruction_id="owner-merge",
            repositories=("repo/demo",),
            tasks=("P9-005",),
            stop_point="merge",
            expires_at="2026-12-26T18:00:00Z",
        )
        # First commit locally to know exact head SHA for simulated live PR metadata.
        # Exercise full flow with a matching PR head by pre-computing via local-commit? No:
        # Test through-merge end-to-end by supplying a dynamic PR state check—actually,
        # let's test failing gates first (checks failed, missing review, changed PR head),
        # and then verify full merge with exact head!
        # Let's test failed checks (stops before commit and push).
        res_fail_checks = deliver_flow(
            work2,
            grant=grant_merge,
            task="P9-005",
            repository="repo/demo",
            branch="feat/merge-me",
            base_branch="main",
            commit_message="feat: blocked by failed check",
            paths=["feature.txt"],
            check_results=[{"check": "test", "status": "failed", "code": 1}],
            now=now,
        )
        assert res_fail_checks["status"] == "stopped"
        assert res_fail_checks["code"] == "checks-failed"
        assert res_fail_checks["pushed"] is False and res_fail_checks["merged"] is False

        # 3. Missing review: commits & pushes feature branch, stops before merge.
        origin_main_before = git(bare2, "rev-parse", "main")
        res_no_review = deliver_flow(
            work2,
            grant=grant_merge,
            task="P9-005",
            repository="repo/demo",
            branch="feat/merge-me",
            base_branch="main",
            commit_message="feat: merge candidate",
            paths=["feature.txt"],
            check_results=passing,
            now=now,
            pr_state={
                "state": "OPEN",
                "head_sha": "0" * 40,
                "base_branch": "main",
                "required_checks_passed": True,
            },
            review_approved=False,
        )
        assert res_no_review["status"] == "stopped"
        assert res_no_review["code"] == "missing-review"
        assert res_no_review["pushed"] is True and res_no_review["merged"] is False
        assert git(bare2, "rev-parse", "main") == origin_main_before

        # 4. Changed PR head: stops before merge when live PR head disagrees with reviewed commit.
        bare3, work3 = make_disposable_repo(tmp, "changed-head")
        origin3_before = git(bare3, "rev-parse", "main")
        git(work3, "checkout", "-q", "-b", "feat/head-drift")
        (work3 / "drift.txt").write_text("drift\n", encoding="utf8")
        res_drift = deliver_flow(
            work3,
            grant=grant_merge,
            task="P9-005",
            repository="repo/demo",
            branch="feat/head-drift",
            base_branch="main",
            commit_message="feat: head drift",
            paths=["drift.txt"],
            check_results=passing,
            now=now,
            pr_state={
                "state": "OPEN",
                "head_sha": "f" * 40,
                "base_branch": "main",
                "required_checks_passed": True,
            },
            review_approved=True,
        )
        assert res_drift["status"] == "stopped"
        assert res_drift["code"] == "pr-head-changed"
        assert res_drift["pushed"] is True and res_drift["merged"] is False
        assert git(bare3, "rev-parse", "main") == origin3_before

        # 5. Full through-merge when head, checks, and review all match.
        bare4, work4 = make_disposable_repo(tmp, "full-merge")
        origin4_before = git(bare4, "rev-parse", "main")
        git(work4, "checkout", "-q", "-b", "feat/ship-it")
        (work4 / "ship.txt").write_text("ready\n", encoding="utf8")
        grant_push = DelegationGrant(
            instruction_id="owner-push",
            repositories=("repo/demo",),
            tasks=("P9-005",),
            stop_point="push",
            expires_at="2026-12-26T18:00:00Z",
        )
        res_push = deliver_flow(
            work4,
            grant=grant_push,
            task="P9-005",
            repository="repo/demo",
            branch="feat/ship-it",
            base_branch="main",
            commit_message="feat: ship it",
            paths=["ship.txt"],
            check_results=passing,
            now=now,
        )
        assert res_push["status"] == "completed" and res_push["pushed"] is True
        assert git(bare4, "rev-parse", "main") == origin4_before

        # Complete the merge with exact reviewed head, passing hosted checks, and review approval.
        res_merged = merge_verified_pr(
            work4,
            grant=grant_merge,
            task="P9-005",
            repository="repo/demo",
            branch="feat/ship-it",
            base_branch="main",
            head_sha=res_push["head_sha"],
            now=now,
            pr_state={
                "state": "OPEN",
                "head_sha": res_push["head_sha"],
                "base_branch": "main",
                "required_checks_passed": True,
            },
            review_approved=True,
            evidence=res_push["evidence"],
        )
        assert res_merged["status"] == "completed" and res_merged["code"] == "merged"
        assert res_merged["merged"] is True and res_merged["pruned_branch"] is True
        assert git(bare4, "rev-parse", "main") == res_merged["merged_sha"]
        assert git(bare4, "rev-parse", "main") != origin4_before
        assert "feat/ship-it" not in git(work4, "branch", "--list")

        # 6. Pre-existing staged file outside explicit paths must stop before committing.
        _, work5 = make_disposable_repo(tmp, "preexisting-staged")
        git(work5, "checkout", "-q", "-b", "feat/staged-guard")
        (work5 / "wanted.txt").write_text("wanted\n", encoding="utf8")
        (work5 / "unrelated.txt").write_text("unrelated\n", encoding="utf8")
        git(work5, "add", "--", "unrelated.txt")
        res_pre = deliver_flow(
            work5,
            grant=grant_local,
            task="P9-005",
            repository="repo/demo",
            branch="feat/staged-guard",
            base_branch="main",
            commit_message="feat: should not include unrelated staged file",
            paths=["wanted.txt"],
            check_results=passing,
            now=now,
        )
        assert res_pre["status"] == "stopped", res_pre
        assert res_pre["code"] == "preexisting-staged-files", res_pre
        assert "unrelated.txt" in res_pre["reason"], res_pre


if __name__ == "__main__":
    test_local_only_and_through_merge_flows()
    print(
        "PASS disposable delivery flows (local-only, through-merge, stop gates)",
        flush=True,
    )
