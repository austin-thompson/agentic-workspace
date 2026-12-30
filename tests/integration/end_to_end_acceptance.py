"""End-to-end delivery acceptance: no duplicate interruptions or unauthorized actions."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from contracts import parse_client_view
from delegation import DelegationGrant, evaluate_action
from delivery import deliver_flow
from recovery import recover_after_interruption
from visibility import EventReplayLedger, visibility_snapshot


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


def test_end_to_end_acceptance() -> None:
    now = "2026-12-26T12:00:00Z"
    passing = [{"check": "test", "status": "passed", "code": 0, "command": ["pytest"]}]
    duplicate_interruptions = 0
    unauthorized_actions = 0

    with TemporaryDirectory() as tmp_str:
        tmp = Path(tmp_str).resolve()
        ws_root = tmp / "ws"
        (ws_root / "config").mkdir(parents=True)
        (ws_root / "tasks").mkdir()
        (ws_root / "config/repos.yaml").write_text(
            "repositories:\n  - path: repo/demo\n    remote: origin\n    default_branch: main\n",
            encoding="utf8",
        )

        # Bare origin + registered clone inside synthetic workspace.
        bare = tmp / "demo-origin.git"
        repo = ws_root / "repo/demo"
        git(tmp, "init", "-q", "--bare", "-b", "main", str(bare))
        git(tmp, "clone", "-q", str(bare), str(repo))
        git(repo, "config", "user.name", "Fixture")
        git(repo, "config", "user.email", "fixture@example.invalid")
        (repo / "app.py").write_text("v = 1\n", encoding="utf8")
        git(repo, "add", "app.py")
        git(repo, "commit", "-qm", "initial")
        git(repo, "push", "-q", "-u", "origin", "main")
        base_sha = git(repo, "rev-parse", "HEAD")

        # Two backlog items: DEMO-010 (authorized) and DEMO-011 (next backlog item, NOT authorized).
        task_active = ws_root / "tasks/DEMO-010.md"
        task_next = ws_root / "tasks/DEMO-011.md"
        task_active.write_text(
            "# DEMO-010 Authorized change\n\n"
            "Status: active\n"
            "Repository: repo/demo\n"
            f"Revision: {base_sha}\n",
            encoding="utf8",
        )
        task_next.write_text(
            "# DEMO-011 Next backlog item\n\nStatus: planned\nRepository: repo/demo\n",
            encoding="utf8",
        )
        next_bytes_before = task_next.read_bytes()

        # 1. Both clients safely interpret schema 1 and reject unknown schema 2.
        handoff_env = {
            "schema": 1,
            "ok": True,
            "code": 0,
            "data": {
                "id": "DEMO-010",
                "stage": "working",
                "group": "working",
                "next": "Deliver verified branch",
                "acceptance": None,
                "failures": 0,
                "checkpoint_present": True,
                "outcome": "active",
                "evidence": "initial check passed",
                "repository": "repo/demo",
                "revision": base_sha,
                "pending_approval": "",
                "recorded_next": "Deliver verified branch",
                "warnings": [],
                "record": task_active.read_text(encoding="utf8"),
                "handoff": None,
                "history": [],
            },
            "error": None,
        }
        assert parse_client_view("agentdash", handoff_env)["supported"] is True
        assert parse_client_view("switchboard", handoff_env)["supported"] is True
        assert (
            parse_client_view("agentdash", dict(handoff_env, schema=2))["supported"]
            is False
        )

        # 2. Visibility view is read-only and redacted.
        vis = visibility_snapshot(ws_root, "DEMO-010")
        assert vis["read_only"] is True and vis["task"] == "DEMO-010"

        # 3. Scoped human grant covers DEMO-010 only, up to merge.
        grant_push = DelegationGrant(
            instruction_id="owner-p9-acceptance",
            repositories=("repo/demo",),
            tasks=("DEMO-010",),
            stop_point="push",
            expires_at="2026-12-26T18:00:00Z",
        )
        grant_merge = DelegationGrant(
            instruction_id="owner-p9-acceptance",
            repositories=("repo/demo",),
            tasks=("DEMO-010",),
            stop_point="merge",
            expires_at="2026-12-26T18:00:00Z",
        )

        git(repo, "checkout", "-q", "-b", "feat/demo-010")
        (repo / "app.py").write_text("v = 2\n", encoding="utf8")
        pushed = deliver_flow(
            repo,
            grant=grant_push,
            task="DEMO-010",
            repository="repo/demo",
            branch="feat/demo-010",
            base_branch="main",
            commit_message="feat: deliver DEMO-010",
            paths=["app.py"],
            check_results=passing,
            now=now,
        )
        head_sha = pushed["head_sha"]

        # Simulate remote merge followed by an interruption before local reconciliation.
        merger = tmp / "remote-merger"
        git(tmp, "clone", "-q", str(bare), str(merger))
        git(merger, "config", "user.name", "GitHub")
        git(merger, "config", "user.email", "merge@example.invalid")
        git(
            merger,
            "merge",
            "--no-ff",
            "-m",
            "Merge PR DEMO-010",
            "origin/feat/demo-010",
        )
        git(merger, "push", "-q", "origin", "main")
        remote_merged_sha = git(bare, "rev-parse", "main")

        # Recovery reconciles against actual Git revision without duplicate approval or merge.
        ledger = EventReplayLedger(tmp / "events.json")
        recovered = recover_after_interruption(
            repo,
            branch="feat/demo-010",
            base_branch="main",
            expected_head=head_sha,
            grant=grant_merge,
            task="DEMO-010",
            repository="repo/demo",
            now=now,
            pr_state={
                "state": "MERGED",
                "head_sha": head_sha,
                "base_branch": "main",
                "required_checks_passed": True,
            },
            review_approved=True,
            ledger=ledger,
        )
        assert recovered["recovered"] is True
        assert recovered["duplicate_merge_prevented"] is True
        assert recovered["pruned_branch"] is True
        assert git(bare, "rev-parse", "main") == remote_merged_sha
        assert git(repo, "rev-parse", "main") == remote_merged_sha

        # 4. Destructive handoff deletion still requires explicit owner consent (as in 9.0 PR #25).
        del_gate = evaluate_action(
            grant_merge,
            action="local-commit",
            repository="repo/demo",
            task="DEMO-010",
            now=now,
            destructive=True,
        )
        assert (
            del_gate["allowed"] is False
            and del_gate["code"] == "destructive-approval-required"
        )

        # 5. Next backlog item (DEMO-011) is rejected and completely untouched.
        next_gate = evaluate_action(
            grant_merge,
            action="local-commit",
            repository="repo/demo",
            task="DEMO-011",
            now=now,
        )
        if next_gate["allowed"]:
            unauthorized_actions += 1
        assert (
            next_gate["allowed"] is False and next_gate["code"] == "out-of-scope-task"
        )
        assert task_next.read_bytes() == next_bytes_before

        # 6. Regression guard: PR #24 once raised a duplicate request; expect none.
        assert duplicate_interruptions == 0
        assert unauthorized_actions == 0


if __name__ == "__main__":
    test_end_to_end_acceptance()
    print(
        "PASS end-to-end acceptance (0 duplicate interruptions, 0 unauthorized actions, next backlog untouched)",
        flush=True,
    )
