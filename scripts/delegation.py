"""Phase 9.2 scoped delegation and stop-point evaluator.

Grants are tied to an explicit human instruction and never inferred from
editable Markdown task files.
"""

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

STOP_ORDER = ("plan", "local-commit", "push", "pr", "merge")
STOP_RANK = {name: idx for idx, name in enumerate(STOP_ORDER)}
SUPPORTED_SCHEMA = 1


@dataclass(frozen=True)
class DelegationGrant:
    instruction_id: str
    repositories: tuple[str, ...]
    tasks: tuple[str, ...]
    stop_point: str
    expires_at: str
    schema: int = SUPPORTED_SCHEMA
    revoked: bool = False
    allow_live_inference: bool = False
    allow_destructive: bool = False
    expected_head: str | None = None
    target_branch: str | None = None


def _parse_utc(timestamp: str) -> datetime:
    value = timestamp[:-1] + "+00:00" if timestamp.endswith("Z") else timestamp
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError(f"Timestamp must include timezone: {timestamp!r}")
    return parsed


def narrow_grant(
    grant: DelegationGrant,
    *,
    stop_point: str | None = None,
    repositories: tuple[str, ...] | None = None,
    tasks: tuple[str, ...] | None = None,
    revoke: bool = False,
) -> DelegationGrant:
    """Return a strictly narrower (or equal) grant. Widening raises ValueError."""
    if grant.stop_point not in STOP_RANK:
        raise ValueError(f"Unknown grant stop point: {grant.stop_point!r}")
    new_stop = grant.stop_point
    if stop_point is not None:
        if stop_point not in STOP_RANK:
            raise ValueError(f"Unknown stop point: {stop_point!r}")
        if STOP_RANK[stop_point] > STOP_RANK[grant.stop_point]:
            raise ValueError("Cannot widen stop point in narrower instruction")
        new_stop = stop_point

    new_repos = grant.repositories
    if repositories is not None:
        if not set(repositories).issubset(set(grant.repositories)):
            raise ValueError("Cannot widen repositories in narrower instruction")
        new_repos = tuple(repositories)

    new_tasks = grant.tasks
    if tasks is not None:
        if not set(tasks).issubset(set(grant.tasks)):
            raise ValueError("Cannot widen tasks in narrower instruction")
        new_tasks = tuple(tasks)

    return replace(
        grant,
        stop_point=new_stop,
        repositories=new_repos,
        tasks=new_tasks,
        revoked=grant.revoked or revoke,
    )


def evaluate_action(
    grant: DelegationGrant,
    *,
    action: str,
    repository: str,
    task: str,
    now: str,
    live_inference: bool = False,
    destructive: bool = False,
    live_pr: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate whether an action is permitted under an explicit human grant."""
    if type(grant.schema) is not int or grant.schema != SUPPORTED_SCHEMA:
        return {
            "allowed": False,
            "code": "unsupported-schema",
            "reason": f"Unsupported delegation schema: {grant.schema!r}",
        }
    if grant.stop_point not in STOP_RANK or action not in STOP_RANK:
        return {
            "allowed": False,
            "code": "invalid-action",
            "reason": f"Unknown action or stop point: {action!r} / {grant.stop_point!r}",
        }
    if grant.revoked:
        return {
            "allowed": False,
            "code": "revoked",
            "reason": "Delegation grant has been revoked.",
        }
    try:
        current = _parse_utc(now)
        expiry = _parse_utc(grant.expires_at)
    except ValueError as err:
        return {"allowed": False, "code": "invalid-timestamp", "reason": str(err)}
    if current > expiry:
        return {
            "allowed": False,
            "code": "expired",
            "reason": f"Delegation grant expired at {grant.expires_at}.",
        }
    if repository not in grant.repositories:
        return {
            "allowed": False,
            "code": "out-of-scope-repository",
            "reason": f"Repository {repository!r} is outside granted scope.",
        }
    if task not in grant.tasks:
        return {
            "allowed": False,
            "code": "out-of-scope-task",
            "reason": f"Task {task!r} is outside granted scope.",
        }
    if live_inference and not grant.allow_live_inference:
        return {
            "allowed": False,
            "code": "live-inference-gated",
            "reason": "Live inference requires explicit owner approval and spending confirmation.",
        }
    if destructive and not grant.allow_destructive:
        return {
            "allowed": False,
            "code": "destructive-approval-required",
            "reason": "Destructive operation requires separate explicit owner approval.",
        }
    if STOP_RANK[action] > STOP_RANK[grant.stop_point]:
        return {
            "allowed": False,
            "code": "exceeds-stop-point",
            "reason": f"Action {action!r} exceeds granted stop point {grant.stop_point!r}.",
        }
    if live_pr is not None:
        state = live_pr.get("state")
        head = live_pr.get("head_sha")
        base = live_pr.get("base_branch")
        if not state or not head or not base:
            return {
                "allowed": False,
                "code": "pr-metadata-unavailable",
                "reason": "Live PR metadata is incomplete or unavailable.",
            }
        if state != "OPEN":
            return {
                "allowed": False,
                "code": "pr-not-open",
                "reason": f"Live PR state is {state!r}, not OPEN.",
            }
        if grant.expected_head and head != grant.expected_head:
            return {
                "allowed": False,
                "code": "pr-head-changed",
                "reason": "Live PR head SHA differs from reviewed head.",
            }
        if grant.target_branch and base != grant.target_branch:
            return {
                "allowed": False,
                "code": "pr-target-changed",
                "reason": f"Live PR target branch {base!r} differs from {grant.target_branch!r}.",
            }
    return {
        "allowed": True,
        "code": "allowed",
        "reason": f"Permitted by instruction {grant.instruction_id} up to {grant.stop_point}.",
    }
