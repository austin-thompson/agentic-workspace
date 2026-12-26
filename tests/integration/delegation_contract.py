"""Verify Phase 9.2 delegation scope, stop points, expiry, revocation and gates."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from delegation import DelegationGrant, evaluate_action, narrow_grant


def test_scope_stop_points_expiry_and_revocation() -> None:
    grant = DelegationGrant(
        instruction_id="owner-2026-12-25-01",
        repositories=(".",),
        tasks=("P9-002", "P9-003"),
        stop_point="merge",
        expires_at="2026-12-26T06:00:00Z",
        expected_head="a" * 40,
        target_branch="main",
    )
    now = "2026-12-26T04:00:00Z"

    # Permitted within scope, stop point, and live open PR.
    ok = evaluate_action(
        grant,
        action="merge",
        repository=".",
        task="P9-003",
        now=now,
        live_pr={"state": "OPEN", "head_sha": "a" * 40, "base_branch": "main"},
    )
    assert ok["allowed"] is True and ok["code"] == "allowed"

    # Expiry blocks further actions.
    expired = evaluate_action(
        grant,
        action="local-commit",
        repository=".",
        task="P9-003",
        now="2026-12-26T07:00:00Z",
    )
    assert expired["allowed"] is False and expired["code"] == "expired"

    # Revocation blocks further actions.
    revoked = narrow_grant(grant, revoke=True)
    res = evaluate_action(
        revoked, action="plan", repository=".", task="P9-003", now=now
    )
    assert res["allowed"] is False and res["code"] == "revoked"

    # Changed targets (repository, task, PR head, PR base, non-open PR, missing PR data).
    assert (
        evaluate_action(
            grant,
            action="local-commit",
            repository="repo/agentdash",
            task="P9-003",
            now=now,
        )["code"]
        == "out-of-scope-repository"
    )
    assert (
        evaluate_action(
            grant, action="local-commit", repository=".", task="P9-004", now=now
        )["code"]
        == "out-of-scope-task"
    )
    assert (
        evaluate_action(
            grant,
            action="merge",
            repository=".",
            task="P9-003",
            now=now,
            live_pr={"state": "MERGED", "head_sha": "a" * 40, "base_branch": "main"},
        )["code"]
        == "pr-not-open"
    )
    assert (
        evaluate_action(
            grant,
            action="merge",
            repository=".",
            task="P9-003",
            now=now,
            live_pr={"state": "OPEN", "head_sha": "b" * 40, "base_branch": "main"},
        )["code"]
        == "pr-head-changed"
    )
    assert (
        evaluate_action(
            grant,
            action="merge",
            repository=".",
            task="P9-003",
            now=now,
            live_pr={"state": "OPEN", "head_sha": "a" * 40, "base_branch": "release"},
        )["code"]
        == "pr-target-changed"
    )
    assert (
        evaluate_action(
            grant, action="merge", repository=".", task="P9-003", now=now, live_pr={}
        )["code"]
        == "pr-metadata-unavailable"
    )

    # Narrower instruction takes precedence; widening raises ValueError.
    narrowed = narrow_grant(grant, stop_point="local-commit", tasks=("P9-003",))
    assert (
        evaluate_action(
            narrowed, action="local-commit", repository=".", task="P9-003", now=now
        )["allowed"]
        is True
    )
    assert (
        evaluate_action(
            narrowed, action="push", repository=".", task="P9-003", now=now
        )["code"]
        == "exceeds-stop-point"
    )
    for kwargs in (
        {"stop_point": "merge"},
        {"repositories": (".", "repo/switchboard")},
        {"tasks": ("P9-002", "P9-003")},
    ):
        try:
            narrow_grant(narrowed, **kwargs)  # type: ignore[arg-type]
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError when widening {kwargs}")

    # Destructive action (e.g., handoff deletion) requires explicit consent.
    assert (
        evaluate_action(
            grant,
            action="local-commit",
            repository=".",
            task="P9-003",
            now=now,
            destructive=True,
        )["code"]
        == "destructive-approval-required"
    )


def test_switchboard_offline_vs_live_split() -> None:
    swb_grant = DelegationGrant(
        instruction_id="owner-swb-offline",
        repositories=("repo/switchboard",),
        tasks=("SWB-004", "SWB-005"),
        stop_point="local-commit",
        expires_at="2026-12-26T06:00:00Z",
        allow_live_inference=False,
    )
    now = "2026-12-26T04:00:00Z"

    # SWB-004 offline synthetic discovery proceeds.
    offline = evaluate_action(
        swb_grant,
        action="local-commit",
        repository="repo/switchboard",
        task="SWB-004",
        now=now,
        live_inference=False,
    )
    assert offline["allowed"] is True

    # SWB-005 live provider validation stays blocked without explicit approval.
    live = evaluate_action(
        swb_grant,
        action="local-commit",
        repository="repo/switchboard",
        task="SWB-005",
        now=now,
        live_inference=True,
    )
    assert live["allowed"] is False and live["code"] == "live-inference-gated"


if __name__ == "__main__":
    test_scope_stop_points_expiry_and_revocation()
    test_switchboard_offline_vs_live_split()
    print(
        "PASS delegation scope, stop points, PR checks and live-call gate", flush=True
    )
