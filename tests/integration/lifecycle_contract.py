"""Verify Phase 9.3 task lifecycle: verified evidence, stale handoffs and gate preservation."""

import hashlib
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from lifecycle import (
    check_verification_freshness,
    evidence_from_results,
    inspect_handoff,
    record_verification_receipt,
    refresh_handoff_preserving_gates,
    validate_task_delivery,
)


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


def snapshot(root: Path) -> dict[Path, bytes | None]:
    return {
        p.relative_to(root): hashlib.sha256(p.read_bytes()).digest()
        if p.is_file()
        else None
        for p in root.rglob("*")
    }


def test_evidence_generation() -> None:
    sha = "a" * 40
    ev = evidence_from_results(
        [
            {
                "check": "lint",
                "status": "passed",
                "code": 0,
                "command": ["ruff", "check"],
            },
            {
                "check": "types",
                "status": "passed",
                "code": 0,
                "command": ["mypy", "scripts"],
            },
        ],
        revision=sha,
        repository=".",
    )
    assert ev["verified"] is True
    assert (
        sha[:7] in ev["line"]
        and "ruff check" in ev["line"]
        and "mypy scripts" in ev["line"]
    )

    for bad_results, bad_sha in (
        ([], sha),
        ([{"check": "lint", "status": "failed", "code": 1}], sha),
        ([{"check": "lint", "status": "unavailable", "code": 127}], sha),
        ([{"check": "lint", "status": "passed", "code": 0}], "not-a-sha"),
    ):
        try:
            evidence_from_results(bad_results, revision=bad_sha)
        except ValueError:
            pass
        else:
            raise AssertionError(
                f"Expected ValueError for {bad_results!r} / {bad_sha!r}"
            )


def test_stale_handoff_unpublished_and_gate_preservation() -> None:
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / "config").mkdir()
        (root / "tasks").mkdir()
        (root / "config/repos.yaml").write_text(
            "repositories:\n  - path: repo/demo\n    remote: origin\n    default_branch: main\n",
            encoding="utf8",
        )
        repo = root / "repo/demo"
        repo.mkdir(parents=True)
        author = ("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid")
        git(repo, "init", "-q", "-b", "main")
        (repo / "app.py").write_text("x = 1\n", encoding="utf8")
        git(repo, "add", "app.py")
        git(repo, *author, "commit", "-qm", "initial")
        sha1 = git(repo, "rev-parse", "HEAD")

        task_path = root / "tasks/DEMO-001.md"
        handoff_path = root / "tasks/DEMO-001-handoff.md"
        task_path.write_text(
            "# DEMO-001 Sample\n\nStatus: active\nRepository: repo/demo\n",
            encoding="utf8",
        )
        handoff_path.write_text(
            "\n".join(
                [
                    "# DEMO-001 handoff",
                    "",
                    "Repository: repo/demo",
                    f"Revision: {sha1}",
                    "Local edits: draft.txt",
                    "Evidence: initial check passed",
                    "Pending approval: Confirm release scope",
                    "Next: Run integration checks",
                ]
            )
            + "\n",
            encoding="utf8",
        )

        # Advance repo HEAD and leave a live untracked edit.
        (repo / "app.py").write_text("x = 2\n", encoding="utf8")
        git(repo, "add", "app.py")
        git(repo, *author, "commit", "-qm", "advance head")
        sha2 = git(repo, "rev-parse", "HEAD")
        (repo / "wip.txt").write_text("unpublished\n", encoding="utf8")

        before = snapshot(root)
        report = inspect_handoff(root, "DEMO-001")
        assert snapshot(root) == before, "inspect_handoff mutated files"
        assert report["stale"] is True
        assert report["unpublished_material"]["has_unpublished"] is True
        assert "wip.txt" in report["unpublished_material"]["live_dirty_paths"]
        assert report["unpublished_material"]["recorded_local_edits"] == "draft.txt"
        assert any("pending-approval:" in g for g in report["outstanding_gates"])
        assert report["can_retire_handoff"] is False
        assert report["requires_owner_consent"] is True

        # Refresh handoff with verified evidence while preserving Pending approval & Local edits.
        ev = evidence_from_results(
            [{"check": "test", "status": "passed", "code": 0, "command": ["pytest"]}],
            revision=sha2,
            repository="repo/demo",
        )
        refreshed = refresh_handoff_preserving_gates(
            handoff_path.read_text(encoding="utf8"),
            new_revision=sha2,
            new_evidence=ev["line"],
        )
        handoff_path.write_text(refreshed, encoding="utf8")
        report2 = inspect_handoff(root, "DEMO-001")
        assert report2["stale"] is False
        assert report2["unpublished_material"]["recorded_local_edits"] == "draft.txt"
        assert any("Confirm release scope" in g for g in report2["outstanding_gates"])
        assert report2["can_retire_handoff"] is False

        # Even once delivered, clean, and gate-free, retirement still requires owner consent.
        (repo / "wip.txt").unlink()
        task_path.write_text(
            f"# DEMO-001 Sample\n\nStatus: complete\nRepository: repo/demo\nEvidence: {ev['line']}\n",
            encoding="utf8",
        )
        handoff_path.write_text(
            "\n".join(
                [
                    "# DEMO-001 handoff",
                    "",
                    "Repository: repo/demo",
                    f"Revision: {sha2}",
                    "Local edits: none",
                    f"Evidence: {ev['line']}",
                    "Pending approval: none",
                    "Next: Retire handoff with owner consent",
                ]
            )
            + "\n",
            encoding="utf8",
        )
        report3 = inspect_handoff(root, "DEMO-001")
        assert report3["stale"] is False
        assert report3["unpublished_material"]["has_unpublished"] is False
        assert report3["outstanding_gates"] == []
        assert report3["can_retire_handoff"] is True
        assert report3["requires_owner_consent"] is True


def test_verification_receipts_and_delivery_guards() -> None:
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / "config").mkdir()
        (root / "tasks").mkdir()
        (root / "scratch/runs").mkdir(parents=True)
        (root / "config/repos.yaml").write_text("repositories: []\n", encoding="utf8")
        author = ("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid")
        git(root, "init", "-q", "-b", "main")
        (root / "file.txt").write_text("v1\n", encoding="utf8")
        git(root, "add", "file.txt")
        git(root, *author, "commit", "-qm", "feat: initial fixture")

        # 1. Record passing receipts and verify freshness passes.
        record_verification_receipt(
            root,
            repository=".",
            action="lint",
            status="passed",
            code=0,
            executed_count=2,
        )
        record_verification_receipt(
            root,
            repository=".",
            action="types",
            status="passed",
            code=0,
            executed_count=2,
        )
        assert (
            check_verification_freshness(
                root, repository=".", required_actions=("lint", "types")
            )
            == []
        )

        # 2. Mutating the working tree immediately invalidates the receipt.
        (root / "file.txt").write_text("v2\n", encoding="utf8")
        stale = check_verification_freshness(
            root, repository=".", required_actions=("lint",)
        )
        assert any(f["rule"] == "delivery.stale-evidence" for f in stale), stale
        (root / "file.txt").write_text("v1\n", encoding="utf8")
        assert check_verification_freshness(root, repository=".") == []

        # 3. Task missing observable criterion fails validate_task_delivery.
        task_path = root / "tasks/P0-010.md"
        task_path.write_text("# P0-010 Sample\n\nStatus: active\n", encoding="utf8")
        findings = validate_task_delivery(root, "P0-010")
        assert any(f["rule"] == "lifecycle.missing-criterion" for f in findings), (
            findings
        )

        # 4. Adding concrete Done when and re-verifying clears all delivery findings.
        task_path.write_text(
            "# P0-010 Sample\n\nStatus: active\nDone when: ws guard passes\n",
            encoding="utf8",
        )
        # Tree changed when task file was added, so receipt is stale until re-verified.
        stale_task = validate_task_delivery(root, "P0-010")
        assert any(f["rule"] == "delivery.stale-evidence" for f in stale_task), (
            stale_task
        )
        record_verification_receipt(
            root,
            repository=".",
            action="lint",
            status="passed",
            code=0,
            executed_count=2,
        )
        record_verification_receipt(
            root,
            repository=".",
            action="types",
            status="passed",
            code=0,
            executed_count=2,
        )
        assert validate_task_delivery(root, "P0-010") == []

        # 5. Agent actor is blocked from recording owner acceptance in checkpoint.py.
        (root / "scripts").mkdir()
        cp = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "scripts/checkpoint.py"),
                "P0-010",
                "accept",
                "approved",
                "--actor",
                "agent",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert cp.returncode != 0
        assert "Agents cannot record owner acceptance" in (cp.stderr + cp.stdout)


if __name__ == "__main__":
    test_evidence_generation()
    test_stale_handoff_unpublished_and_gate_preservation()
    test_verification_receipts_and_delivery_guards()
    print(
        "PASS task lifecycle evidence, stale handoffs and gate preservation", flush=True
    )
