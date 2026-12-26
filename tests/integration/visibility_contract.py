"""Verify Phase 9.5 redacted visibility and idempotent event replay."""

import hashlib
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from visibility import EventReplayLedger, redact_text, visibility_snapshot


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


def test_redaction_and_read_only_visibility() -> None:
    sample = (
        r"Bearer eyJhbGciOiJIUzI1NiJ9 token=supersecret123 "
        r"ghp_1234567890abcdef1234 C:\Users\alice\docs /home/bob/key"
    )
    cleaned = redact_text(sample)
    for leaked in (
        "eyJhbGciOiJIUzI1NiJ9",
        "supersecret123",
        "ghp_1234",
        "alice",
        "bob",
    ):
        assert leaked not in cleaned, f"Secret or user path leaked: {cleaned}"
    assert "[REDACTED]" in cleaned and "<user-home>" in cleaned

    with TemporaryDirectory() as tmp_str:
        root = Path(tmp_str).resolve()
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
        sha = git(repo, "rev-parse", "HEAD")

        (root / "tasks/DEMO-002.md").write_text(
            "# DEMO-002 Visibility check\n\n"
            "Status: active\n"
            "Repository: repo/demo\n"
            f"Revision: {sha}\n"
            r"Pending approval: Rotate sk-live-secret999999 in C:\Users\alice\env"
            "\n",
            encoding="utf8",
        )

        before = snapshot(root)
        view = visibility_snapshot(root, "DEMO-002")
        assert snapshot(root) == before, "visibility_snapshot mutated files"
        assert view["schema"] == 1 and view["read_only"] is True
        assert view["blocked"] is True
        joined = " ".join(view["blockers"])
        assert "sk-live-secret999999" not in joined and "alice" not in joined
        assert "[REDACTED]" in joined and "<user-home>" in joined


def test_idempotent_event_replay() -> None:
    with TemporaryDirectory() as tmp_str:
        ledger_path = Path(tmp_str) / "events.json"
        counter = {"runs": 0}

        def do_work() -> str:
            counter["runs"] += 1
            return f"run-{counter['runs']}"

        ledger = EventReplayLedger(ledger_path)
        first = ledger.dispatch("evt-001", "push-branch", do_work)
        assert first["executed"] is True and first["duplicate"] is False
        assert counter["runs"] == 1

        # Replaying in the same process does not duplicate the action.
        dup = ledger.dispatch("evt-001", "push-branch", do_work)
        assert dup["executed"] is False and dup["duplicate"] is True
        assert counter["runs"] == 1

        # Replaying after reloading from disk does not duplicate either.
        reloaded = EventReplayLedger(ledger_path)
        dup2 = reloaded.dispatch("evt-001", "push-branch", do_work)
        assert dup2["executed"] is False and dup2["duplicate"] is True
        assert counter["runs"] == 1

        # A distinct event ID executes normally.
        second = reloaded.dispatch("evt-002", "open-pr", do_work)
        assert second["executed"] is True and second["duplicate"] is False
        assert counter["runs"] == 2


if __name__ == "__main__":
    test_redaction_and_read_only_visibility()
    test_idempotent_event_replay()
    print("PASS redacted visibility and idempotent event replay", flush=True)
