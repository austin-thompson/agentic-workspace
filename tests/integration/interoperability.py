"""Cross-process checks against synthetic Git repositories, using the public CLI."""

import json
import re
import subprocess
import sys

from workspace_day import check, invoke


def data(root, env, *args):
    return json.loads(invoke(root, env, "--json", *args))["data"]


def failed_acceptance(root, env, task, snapshot):
    # Simulate a locked checkpoint after Markdown replacement, even on Linux.
    script = """
import pathlib, runpy, sys
sys.path.insert(0, 'scripts')
replace = pathlib.Path.replace
def locked(self, target):
    if target.name == 'state.json':
        raise PermissionError('fixture checkpoint locked')
    return replace(self, target)
pathlib.Path.replace = locked
runpy.run_path('scripts/checkpoint.py', run_name='__main__')
"""
    before = snapshot(root)
    proc = subprocess.run(
        [sys.executable, "-B", "-c", script, task, "accept", "owner decision"],
        cwd=root,
        env=env,
        capture_output=True,
        check=False,
    )
    check(
        proc.returncode and b"fixture checkpoint locked" in proc.stderr,
        "missing write failure",
    )
    check(snapshot(root) == before, "failed acceptance left partial state")


def task_contract(root, env, git, snapshot):
    before = snapshot(root)
    for task in (
        "../tasks/OSRS-005",
        "osrs-005",
        "P08-001",
        "P00-001",
        "P-1-001",
        "P8-0001",
        "X-12",
        "FOO-１２３",
        "OSRS-005-handoff",
    ):
        invoke(root, env, "handoff", task, code=2)
    invoke(root, env, "handoff", "MISSING-123", code=1)
    invoke(root, env, "remote", "OSRS-005", git(root, "rev-parse", "HEAD"), code=2)
    demo = root / "tasks/DEMO-005.md"
    demo.write_text(
        "# DEMO-005 Delivered fixture\n\nStatus: complete\nEvidence: Verified in fixture.\n",
        encoding="utf8",
    )
    before = snapshot(root)
    for task in ("DEMO-005", "P8-999"):
        item = data(root, env, "handoff", task)
        check(
            item["outcome"] == "delivered"
            and item["evidence"]
            and not item["checkpoint_present"],
            "delivery evidence lost on clone",
        )
        check(
            item["stage"] == "ready"
            and item["group"] != "ready"
            and "start the task" not in item["next"],
            "restarted delivered work",
        )
        check(
            item["next"] in invoke(root, env, "task", "next", task),
            "text and JSON disagree",
        )
        invoke(root, env, "start", task, "accidental restart", code=1)
    check(
        before == snapshot(root), "handoff inspection or rejected start mutated fixture"
    )
    demo.unlink()

    revision = git(root, "rev-parse", "HEAD")
    check(
        data(root, env, "remote", "P8-999", revision)["id"] == "P8-999",
        "phase title lookup",
    )
    for phase in ("P10-987", "P12345-987"):
        invoke(root, env, "task", "create", phase, "Future phase fixture")
        invoke(root, env, "start", phase, "baseline")
        check(
            data(root, env, "handoff", phase)["stage"] == "working",
            "future phase checkpoint",
        )
        check(phase in invoke(root, env, "plan", phase), "future phase plan")
    active = {row["id"] for row in data(root, env, "tasks")}
    check(
        {"P10-987", "P12345-987"} <= active and "P8-999" not in active,
        "default task list should show active tasks only",
    )
    listed = {row["id"] for row in data(root, env, "tasks", "--all")}
    check({"P8-999", "P10-987", "P12345-987"} <= listed, "phase missing from full list")

    task = "DEMO-012"
    invoke(root, env, "task", "create", task, "Project fixture")
    invoke(root, env, "start", task, "baseline")
    invoke(root, env, "blocked", task, "fixture unavailable")
    item = data(root, env, "handoff", task)
    check(
        item["stage"] == "blocked" and item["checkpoint_present"], "project checkpoint"
    )
    check(
        any(
            row["id"] == task and row["next"] == item["next"]
            for row in data(root, env, "tasks")
        ),
        "project missing from list",
    )
    check(task in invoke(root, env, "plan", task, "P8-999"), "project plan")
    invoke(root, env, "task", "resume", task, "fixture restored")
    invoke(root, env, "done", task, "fixture passed")
    check(
        data(root, env, "task", "show", task)["stage"] == "verified",
        "project verification",
    )

    link = root / "tasks" / (task + "-handoff.md")
    link.write_bytes(b"\xff")
    try:
        before = snapshot(root)
        invoke(root, env, "task", "fail", task, "unreadable handoff", code=1)
        check(snapshot(root) == before, "unreadable handoff consumed a retry")
    finally:
        link.unlink()
    try:
        link.symlink_to(root / "README.md")
    except (OSError, NotImplementedError):
        print("SKIP handoff symlink creation unavailable", flush=True)
    else:
        try:
            check(
                "Unsafe handoff" in invoke(root, env, "handoff", task, code=1),
                "unsafe link",
            )
        finally:
            link.unlink()

    # Repo-scoped task discovery via config/repos.yaml
    registry = (root / "config/repos.yaml").read_text(encoding="utf8")
    repo_match = re.search(r"^  - path: (repo/.+)$", registry, re.MULTILINE)
    assert repo_match is not None
    repo_rel = repo_match.group(1)
    repo_tasks = root / repo_rel / "tasks"
    repo_tasks.mkdir(parents=True, exist_ok=True)
    (repo_tasks / "README.md").write_text("# Repo tasks\n", encoding="utf8")
    repo_task = repo_tasks / "REPO-101.md"
    repo_task.write_text(
        "# REPO-101 Standalone repo task\n\n"
        "Status: planned\n"
        "Repository: .\n"
        "Pending approval: owner confirmation\n",
        encoding="utf8",
    )
    dup_root_task = root / "tasks/REPO-101.md"
    try:
        listed_repo = {row["id"]: row for row in data(root, env, "tasks")}
        check(
            "REPO-101" in listed_repo
            and listed_repo["REPO-101"]["repository"] == repo_rel,
            "repo task discovery missing or wrong repository",
        )
        repo_handoff = data(root, env, "handoff", "REPO-101")
        check(
            repo_handoff["repository"] == repo_rel
            and repo_handoff["group"] == "review-needed"
            and not repo_handoff["checkpoint_present"],
            "repo task handoff failed",
        )
        repo_vis = data(root, env, "visibility", "REPO-101")
        check(
            repo_vis["repository"] == repo_rel and repo_vis["blocked"] is True,
            "repo task visibility failed",
        )
        invoke(root, env, "task", "create", "REPO-101", "Collide", code=1)
        dup_root_task.write_text("# REPO-101 Duplicate\n", encoding="utf8")
        check(
            "Duplicate task ID" in invoke(root, env, "tasks", code=1),
            "duplicate task ID not rejected in tasks",
        )
        check(
            "Duplicate task ID" in invoke(root, env, "handoff", "REPO-101", code=1),
            "duplicate task ID not rejected in handoff",
        )
    finally:
        dup_root_task.unlink(missing_ok=True)
        repo_task.unlink(missing_ok=True)
        (repo_tasks / "README.md").unlink(missing_ok=True)
        if repo_tasks.exists():
            repo_tasks.rmdir()

    print(
        "PASS project IDs, portable delivery evidence and hosted lookup boundary",
        flush=True,
    )


def transfer(temp, source, env, git, snapshot):
    task = "DEMO-417"
    first, fresh = temp / "first agent", temp / "fresh agent"
    git(temp, "clone", "-q", "--no-local", str(source), str(first))
    registry = (first / "config/repos.yaml").read_text(encoding="utf8")
    match = re.search(r"^  - path: (repo/.+)$", registry, re.MULTILINE)
    assert match is not None
    rel = match.group(1)
    project = first / rel
    project.mkdir(parents=True)
    author = ("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid")
    git(project, "init", "-q", "-b", "main")
    (project / "tested").write_text("verified")
    git(project, "add", "tested")
    git(project, *author, "commit", "-qm", "tested revision")
    sha = git(project, "rev-parse", "HEAD")

    invoke(first, env, "task", "create", task, "Portable evidence")
    invoke(first, env, "start", task, "baseline")
    invoke(first, env, "done", task, "tested file verified")
    invoke(first, env, "task", "review", task, "fixture reviewed")
    portable = "DEMO-419"
    invoke(first, env, "task", "create", portable, "Review without a handoff file")
    invoke(first, env, "start", portable, "baseline")
    invoke(first, env, "done", portable, "verified")
    invoke(first, env, "task", "review", portable, "private review detail")
    portable_path = f"tasks/{portable}.md"
    check(
        "private review detail"
        not in (first / portable_path).read_text(encoding="utf8"),
        "review history leaked into portable record",
    )
    note = f"tasks/{task}-handoff.md"
    text = (
        f"# Transfer\nRepository: {rel}\nRevision: {sha}\nLocal edits: none\n"
        "Evidence: tested file verified\nPending approval: owner release decision\n"
        "Next: confirm release scope\n"
    )
    (first / note).write_text(text, encoding="utf8")
    git(first, "add", "--", note, f"tasks/{task}.md", portable_path)
    git(first, *author, "commit", "-qm", "share task and handoff only")
    (project / "unrelated").write_text("preserve")
    (first / "unrelated").write_text("keep")

    def recover(root, local):
        before = snapshot(root)
        check(rel in data(root, env, "context")["projects"], "missing project")
        check(
            any(
                row["name"] == "handoff"
                for row in data(root, env, "commands")["commands"]
            ),
            "missing handoff command",
        )
        report = invoke(root, env, "handoff", task)
        item = data(root, env, "handoff", task)
        check(
            item["repository"] == rel
            and item["revision"] == sha
            and not item["warnings"],
            "incorrect handoff location or revision",
        )
        check(
            item["checkpoint_present"] == local
            and item["history"]
            == (
                [
                    ["start", "baseline"],
                    ["verify", "tested file verified"],
                    ["review", "fixture reviewed"],
                ]
                if local
                else []
            ),
            "checkpoint history leaked or lost",
        )
        check(
            item["stage"] == ("awaiting-acceptance" if local else "ready")
            and item["group"] != "ready"
            and "owner release decision" in item["next"]
            and item["recorded_next"] == "confirm release scope",
            "lost approval gate",
        )
        check(
            all(
                value and value in report
                for value in (item["evidence"], item["next"], item["handoff"], sha)
            ),
            "text handoff mismatch",
        )
        check(
            (root / rel / "tested").read_text() == "verified",
            "cannot reproduce fixture check",
        )
        check(before == snapshot(root), "handoff changed files")

    recover(first, True)
    git(temp, "clone", "-q", "--no-local", str(first), str(fresh))
    git(fresh, "clone", "-q", "--no-local", str(project), rel)
    check(not (fresh / "scratch").exists(), "local state copied")
    recover(fresh, False)
    before = snapshot(fresh)
    item = data(fresh, env, "handoff", portable)
    check(
        not item["checkpoint_present"]
        and item["group"] == "awaiting-acceptance"
        and "human acceptance" in item["next"],
        "review gate lost without handoff file",
    )
    invoke(fresh, env, "start", portable, "restart", code=1)
    invoke(fresh, env, "task", "accept", portable, "no local review", code=1)
    check(snapshot(fresh) == before, "rejected restart changed fresh clone")
    failed_acceptance(first, env, portable, snapshot)
    invoke(first, env, "task", "accept", portable, "private owner decision")
    accepted = (first / portable_path).read_text(encoding="utf8")
    check(
        "Acceptance: recorded" in accepted and "private owner decision" not in accepted,
        "acceptance marker or privacy",
    )
    (fresh / portable_path).write_text(accepted, encoding="utf8")
    invoke(fresh, env, "start", portable, "restart accepted task", code=1)
    invoke(fresh, env, "start", task, "restart", code=1)
    invoke(fresh, env, "task", "accept", task, "premature", code=1)
    git(fresh / rel, *author, "commit", "--allow-empty", "-qm", "new revision")
    stale = data(fresh, env, "handoff", task)
    check(
        stale["warnings"] and "before edits" in stale["next"], "stale revision ignored"
    )
    current = git(fresh / rel, "rev-parse", "HEAD")
    (fresh / note).write_text(text.replace(sha, current))
    updated = data(fresh, env, "handoff", task)
    check(
        not updated["warnings"] and "owner release decision" in updated["next"],
        "lost gate",
    )
    (fresh / note).write_text(text.replace(sha, current) + "Status: complete\n")
    check(
        "Conflicting Status" in data(fresh, env, "handoff", task)["next"],
        "conflict ignored",
    )
    invoke(fresh, env, "start", task, "conflicting records", code=1)
    resolved = text.replace(sha, current).replace("owner release decision", "none")
    # Even after the separate release gate clears, owner review still applies.
    (fresh / note).write_text(resolved)
    invoke(fresh, env, "start", task, "review still pending", code=1)
    # Simulate another active transfer without a previous review.
    task = "DEMO-420"
    invoke(fresh, env, "task", "create", task, "Recover active task")
    note = f"tasks/{task}-handoff.md"
    for invalid in (
        resolved.replace(rel, "../escape"),
        resolved.replace(current, "abcdef"),
        resolved.replace("Local edits: none", "Local edits: missing patch"),
    ):
        (fresh / note).write_text(invalid)
        check(data(fresh, env, "handoff", task)["warnings"], "unsafe recovery")
        invoke(fresh, env, "start", task, "unverified recovery", code=1)
    (fresh / note).write_text(resolved)
    check(
        data(fresh, env, "handoff", task)["group"] == "recover",
        "missing recovery route",
    )
    invoke(fresh, env, "start", task, "rechecked progress after fixture approval")
    (fresh / note).write_text(resolved.replace(current, sha))
    invoke(fresh, env, "done", task, "stale", code=1)
    check(
        data(fresh, env, "handoff", task)["stage"] == "working",
        "stale evidence advanced",
    )
    (fresh / note).write_text(resolved)
    invoke(fresh, env, "done", task, "reverified")
    (fresh / note).write_text(text.replace(sha, current))
    invoke(fresh, env, "task", "review", task, "pending", code=1)
    blocked = fresh / "tasks/DEMO-418.md"
    blocked.write_text("# Waiting\nStatus: blocked\n")
    invoke(fresh, env, "start", blocked.stem, "bypass", code=1)
    print(
        "PASS cross-process transfer, fresh clone, stale revision and recovery",
        flush=True,
    )
