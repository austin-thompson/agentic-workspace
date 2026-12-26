"""Phase 9.8 recovery: reconcile actual Git revisions before retrying around merge boundaries."""

import subprocess
from pathlib import Path
from typing import Any

from delegation import DelegationGrant
from delivery import merge_verified_pr
from visibility import EventReplayLedger


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf8",
        check=False,
    )


def _git_ok(repo: Path, *args: str) -> str:
    proc = _git(repo, *args)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr or proc.stdout}")
    return proc.stdout.strip()


def reconcile_merge_state(
    repo: Path,
    *,
    branch: str,
    base_branch: str,
    expected_head: str,
    remote_name: str = "origin",
) -> dict[str, Any]:
    """Fetch remote and compare expected_head against actual remote/local revisions."""
    _git_ok(repo, "fetch", remote_name)
    remote_base_ref = f"refs/remotes/{remote_name}/{base_branch}"
    remote_base_sha = _git_ok(repo, "rev-parse", remote_base_ref)
    local_base_sha = _git_ok(repo, "rev-parse", f"refs/heads/{base_branch}")
    branch_ref = _git(repo, "rev-parse", "--verify", f"refs/heads/{branch}")
    local_branch_exists = branch_ref.returncode == 0
    local_branch_sha = branch_ref.stdout.strip() if local_branch_exists else None

    merged_check = _git(
        repo, "merge-base", "--is-ancestor", expected_head, remote_base_ref
    )
    if merged_check.returncode == 0:
        return {
            "state": "already-merged",
            "should_retry_merge": False,
            "should_fast_forward_local": local_base_sha != remote_base_sha,
            "should_prune_branch": local_branch_exists,
            "remote_base_sha": remote_base_sha,
            "local_branch_sha": local_branch_sha,
        }

    if not local_branch_exists or local_branch_sha != expected_head:
        return {
            "state": "head-diverged",
            "should_retry_merge": False,
            "should_fast_forward_local": False,
            "should_prune_branch": False,
            "remote_base_sha": remote_base_sha,
            "local_branch_sha": local_branch_sha,
        }

    return {
        "state": "pending-merge",
        "should_retry_merge": True,
        "should_fast_forward_local": False,
        "should_prune_branch": False,
        "remote_base_sha": remote_base_sha,
        "local_branch_sha": local_branch_sha,
    }


def recover_after_interruption(
    repo: Path,
    *,
    branch: str,
    base_branch: str,
    expected_head: str,
    grant: DelegationGrant,
    task: str,
    repository: str,
    now: str,
    pr_state: dict[str, Any] | None,
    review_approved: bool,
    remote_name: str = "origin",
    ledger: EventReplayLedger | None = None,
) -> dict[str, Any]:
    """Reconcile actual Git state before retrying a merge after an interruption."""
    state = reconcile_merge_state(
        repo,
        branch=branch,
        base_branch=base_branch,
        expected_head=expected_head,
        remote_name=remote_name,
    )
    if state["state"] == "already-merged":
        _git_ok(repo, "checkout", base_branch)
        if state["should_fast_forward_local"]:
            _git_ok(repo, "merge", "--ff-only", f"{remote_name}/{base_branch}")
        pruned = False
        if state["should_prune_branch"]:
            anc = _git(
                repo,
                "merge-base",
                "--is-ancestor",
                f"refs/heads/{branch}",
                f"refs/remotes/{remote_name}/{base_branch}",
            )
            if anc.returncode == 0:
                _git_ok(repo, "branch", "-d", "--", branch)
                pruned = True
        return {
            "recovered": True,
            "action": "reconciled-post-merge",
            "duplicate_merge_prevented": True,
            "merged": True,
            "merged_sha": state["remote_base_sha"],
            "pruned_branch": pruned,
        }

    if state["state"] == "head-diverged":
        return {
            "recovered": False,
            "action": "stop-head-diverged",
            "duplicate_merge_prevented": False,
            "merged": False,
            "pruned_branch": False,
        }

    def run_merge() -> dict[str, Any]:
        return merge_verified_pr(
            repo,
            grant=grant,
            task=task,
            repository=repository,
            branch=branch,
            base_branch=base_branch,
            head_sha=expected_head,
            now=now,
            pr_state=pr_state,
            review_approved=review_approved,
            remote_name=remote_name,
        )

    if ledger is not None:
        dispatched = ledger.dispatch(f"merge:{expected_head}", "merge", run_merge)
        if dispatched["duplicate"]:
            return {
                "recovered": True,
                "action": "skipped-duplicate-event",
                "duplicate_merge_prevented": True,
                "merged": False,
                "pruned_branch": False,
            }
        merge_res = dispatched["result"]
    else:
        merge_res = run_merge()

    return {
        "recovered": merge_res["status"] == "completed",
        "action": "completed-pre-merge-retry"
        if merge_res["status"] == "completed"
        else merge_res["code"],
        "duplicate_merge_prevented": False,
        "merged": bool(merge_res.get("merged")),
        "merged_sha": merge_res.get("merged_sha"),
        "pruned_branch": bool(merge_res.get("pruned_branch")),
    }
