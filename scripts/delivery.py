"""Phase 9.4 delivery coordinator for local-only and through-merge flows."""

from dataclasses import replace
from pathlib import Path
from typing import Any

from delegation import DelegationGrant, evaluate_action
from lifecycle import evidence_from_results
from ws_io import git_ok, git_run, normalize_rel_path


def prune_merged_branch(
    repo: Path, branch: str, remote_name: str, base_branch: str
) -> bool:
    anc = git_run(
        repo,
        "merge-base",
        "--is-ancestor",
        f"refs/heads/{branch}",
        f"refs/remotes/{remote_name}/{base_branch}",
    )
    if anc.returncode != 0:
        return False
    git_ok(repo, "branch", "-d", "--", branch)
    return True


def merge_verified_pr(
    repo: Path,
    *,
    grant: DelegationGrant,
    task: str,
    repository: str,
    branch: str,
    base_branch: str,
    head_sha: str,
    now: str,
    pr_state: dict[str, Any] | None,
    review_approved: bool,
    remote_name: str = "origin",
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify PR metadata, required checks, review approval and delegation before merging."""
    if pr_state is None:
        return {
            "status": "stopped",
            "code": "pr-metadata-unavailable",
            "reason": "Missing live PR metadata for merge gate.",
            "head_sha": head_sha,
            "pushed": True,
            "merged": False,
            "evidence": evidence,
        }
    if not pr_state.get("required_checks_passed", False):
        return {
            "status": "stopped",
            "code": "checks-failed",
            "reason": "Required hosted PR checks have not passed.",
            "head_sha": head_sha,
            "pushed": True,
            "merged": False,
            "evidence": evidence,
        }
    if not review_approved:
        return {
            "status": "stopped",
            "code": "missing-review",
            "reason": "Independent review approval is missing.",
            "head_sha": head_sha,
            "pushed": True,
            "merged": False,
            "evidence": evidence,
        }

    bound_grant = replace(grant, expected_head=head_sha, target_branch=base_branch)
    merge_gate = evaluate_action(
        bound_grant,
        action="merge",
        repository=repository,
        task=task,
        now=now,
        live_pr=pr_state,
    )
    if not merge_gate["allowed"]:
        return {
            "status": "stopped",
            "code": merge_gate["code"],
            "reason": merge_gate["reason"],
            "head_sha": head_sha,
            "pushed": True,
            "merged": False,
            "evidence": evidence,
        }

    git_ok(repo, "checkout", base_branch)
    git_ok(repo, "merge", "--no-ff", "-m", f"Merge {branch}", branch)
    merged_sha = git_ok(repo, "rev-parse", "HEAD")
    git_ok(repo, "push", remote_name, base_branch)
    git_ok(repo, "fetch", remote_name)
    pruned = prune_merged_branch(repo, branch, remote_name, base_branch)

    return {
        "status": "completed",
        "code": "merged",
        "stopped_at": "merge",
        "head_sha": head_sha,
        "merged_sha": merged_sha,
        "pushed": True,
        "merged": True,
        "pruned_branch": pruned,
        "evidence": evidence,
    }


def deliver_flow(
    repo: Path,
    *,
    grant: DelegationGrant,
    task: str,
    repository: str,
    branch: str,
    base_branch: str,
    commit_message: str,
    paths: list[str],
    check_results: list[dict[str, Any]],
    now: str,
    remote_name: str = "origin",
    pr_state: dict[str, Any] | None = None,
    review_approved: bool = False,
) -> dict[str, Any]:
    """Execute a scoped local-only or through-merge delivery flow in a repository."""
    if not paths:
        return {
            "status": "stopped",
            "code": "no-paths",
            "reason": "Explicit file paths are required for staging.",
            "pushed": False,
            "merged": False,
        }
    if branch == base_branch:
        return {
            "status": "stopped",
            "code": "protected-base-branch",
            "reason": f"Refusing to commit directly to base branch {base_branch!r}.",
            "pushed": False,
            "merged": False,
        }

    # Check local-commit authorization before mutating Git state.
    commit_gate = evaluate_action(
        grant,
        action="local-commit",
        repository=repository,
        task=task,
        now=now,
    )
    if not commit_gate["allowed"]:
        return {
            "status": "stopped",
            "code": commit_gate["code"],
            "reason": commit_gate["reason"],
            "pushed": False,
            "merged": False,
        }

    # Require passing checks before committing or publishing.
    if not check_results or any(
        item.get("status") != "passed" or item.get("code") != 0
        for item in check_results
    ):
        return {
            "status": "stopped",
            "code": "checks-failed",
            "reason": "Required checks did not pass.",
            "pushed": False,
            "merged": False,
        }

    current_branch = git_ok(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if current_branch != branch:
        return {
            "status": "stopped",
            "code": "wrong-branch",
            "reason": f"Expected branch {branch!r}, found {current_branch!r}.",
            "pushed": False,
            "merged": False,
        }

    normalized_paths = [normalize_rel_path(p) for p in paths]
    if any(
        not p or ".." in Path(p).parts or Path(p).is_absolute()
        for p in normalized_paths
    ):
        return {
            "status": "stopped",
            "code": "unsafe-paths",
            "reason": "Explicit paths must be relative paths inside the repository.",
            "pushed": False,
            "merged": False,
        }

    # Refuse to silently commit unrelated pre-existing staged changes.
    cached = git_run(repo, "diff", "--cached", "--name-only")
    if cached.returncode == 0:
        existing_staged = [
            line.strip().replace("\\", "/")
            for line in cached.stdout.splitlines()
            if line.strip()
        ]
        unexpected = [p for p in existing_staged if p not in set(normalized_paths)]
        if unexpected:
            return {
                "status": "stopped",
                "code": "preexisting-staged-files",
                "reason": (
                    "Pre-existing staged files outside explicit paths: "
                    + ", ".join(unexpected)
                ),
                "pushed": False,
                "merged": False,
            }

    git_ok(repo, "add", "--", *normalized_paths)
    git_ok(repo, "commit", "-m", commit_message, "--", *normalized_paths)
    head_sha = git_ok(repo, "rev-parse", "HEAD")
    evidence = evidence_from_results(
        check_results, revision=head_sha, repository=repository
    )

    if grant.stop_point == "local-commit":
        return {
            "status": "completed",
            "code": "stopped-at-local-commit",
            "stopped_at": "local-commit",
            "head_sha": head_sha,
            "merged_sha": None,
            "pushed": False,
            "merged": False,
            "pruned_branch": False,
            "evidence": evidence,
        }

    push_gate = evaluate_action(
        grant, action="push", repository=repository, task=task, now=now
    )
    if not push_gate["allowed"]:
        return {
            "status": "stopped",
            "code": push_gate["code"],
            "reason": push_gate["reason"],
            "head_sha": head_sha,
            "pushed": False,
            "merged": False,
            "evidence": evidence,
        }

    git_ok(repo, "push", "-u", remote_name, branch)
    if grant.stop_point in ("push", "pr"):
        return {
            "status": "completed",
            "code": f"stopped-at-{grant.stop_point}",
            "stopped_at": grant.stop_point,
            "head_sha": head_sha,
            "merged_sha": None,
            "pushed": True,
            "merged": False,
            "pruned_branch": False,
            "evidence": evidence,
        }

    return merge_verified_pr(
        repo,
        grant=grant,
        task=task,
        repository=repository,
        branch=branch,
        base_branch=base_branch,
        head_sha=head_sha,
        now=now,
        pr_state=pr_state,
        review_approved=review_approved,
        remote_name=remote_name,
        evidence=evidence,
    )
