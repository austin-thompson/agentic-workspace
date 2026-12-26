"""Exercise the public CLI in separate processes inside the disposable clone."""

import json
import subprocess
import sys
from itertools import count


def invoke(root, env, *args, code=0):
    proc = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(root / "scripts/ws.py"), *args],
        cwd=root / "tasks",
        env=env,
        capture_output=True,
        encoding="utf8",
        check=False,
    )
    if proc.returncode != code:
        raise SystemExit(
            f"FAIL ws {args} expected {code}, got {proc.returncode}: {proc.stdout}{proc.stderr}"
        )
    return proc.stdout + proc.stderr


def check(ok, label):
    if not ok:
        raise SystemExit("FAIL ws " + label)


def command_contract(root, env, snapshot):
    before = snapshot(root)
    for args in [(), ("help",), ("-h",), ("--help",)]:
        check("Usage" in invoke(root, env, *args), "help")
    for args in [
        ("unknown",),
        ("status", "extra"),
        ("run", "echo"),
        ("task", "create", "../escape", "bad"),
    ]:
        invoke(root, env, *args, code=2)
    for name in ("test", "types", "lint", "check"):
        check("--project" in invoke(root, env, "help", name), "native help")
    invoke(root, env, "lint", "--project", "../escape", code=1)
    result = invoke(root, env, "status", code=1)
    check("Missing standalone clone" in result and "clean" in result, "missing clone")
    invoke(root, env, "run", "morning", code=1)
    after = snapshot(root)
    changes = [
        str(p) for p in after.keys() | before.keys() if after.get(p) != before.get(p)
    ]
    check(after == before, f"inspection modified files {changes}")
    sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, env=env, text=True
    ).strip()
    result = invoke(root, env, "remote", "P3-001", sha)
    check(
        "Remote operation" in result
        and result == invoke(root, env, "remote", "P3-001", sha),
        "repeat approved remote lookup",
    )
    invoke(root, env, "remote", "P3-001", "0" * 40, code=1)
    invoke(root, env, "remote", "../private", sha, code=2)
    check(snapshot(root) == before, "remote lookup wrote files")
    note = invoke(root, env, "recall", "independent project histories")
    check(
        "knowledge/decisions/DEC-001-local-first.md:" in note, "recover decision source"
    )
    invoke(root, env, "recall", "no-such-decision-7a9cda", code=1)
    check(snapshot(root) == before, "recall changed files")
    audit = (root / ".github/workflows/audit.yml").read_text(encoding="utf8")
    check(
        all(
            value in audit
            for value in (
                "timeout-minutes: 5",
                "contents: read",
                "persist-credentials: false",
                "vars.WS_WEEKLY_AUDIT == 'enabled'",
                "python3 -B tests/integration/verify.py targeted",
                "GITHUB_STEP_SUMMARY",
            )
        ),
        "bounded audit",
    )
    print("PASS ws usage, failure codes and read-only status", flush=True)


def working_day(root, env, snapshot, project):
    def ws(*args, code=0):
        return invoke(root, env, *args, code=code)

    occupied = root / "tasks/P2-987.md"
    if not occupied.exists():
        occupied.write_text("# Existing task\n", encoding="utf8")
    saved = occupied.read_bytes()
    task = next(
        name
        for n in count()
        if (name := f"P{n // 1000}-{n % 1000:03d}") != "P0-001"
        and not (root / "tasks" / (name + ".md")).exists()
    )
    before = snapshot(root)
    morning = ws("run", "morning")
    check("main" in morning and "dirty" in morning and "OK repo/" in morning, "morning")
    check(before == snapshot(root), "morning changed files")
    original = snapshot(project)
    ws("task", "show", task, code=1)
    ws("plan", task, code=1)
    ws("task", "create", task, "Test day")
    ws("task", "create", task, "Overwrite", code=1)
    check("Test day" in ws("task", "list") and "dirty" in ws("status"), "created task")
    ws("task", "start", task, "--help")
    check("--help" in ws("task", "show", task), "leading dash evidence")
    state = root / "scratch/runs" / task / "state.json"
    valid = state.read_bytes()
    legacy = json.loads(valid)
    check(legacy.pop("schema") == 1, "checkpoint schema")
    state.write_text(json.dumps(legacy))
    ws("task", "show", task)
    bad_cases: tuple[dict[str, object], ...] = (
        {"schema": 2},
        {"schema": True},
        {"history": [["start"]]},
        {"stage": []},
        {"failures": True},
    )
    for bad in bad_cases:
        state.write_text(json.dumps(dict(json.loads(valid), **bad)), encoding="utf8")
        ws("task", "show", task, code=1)
    misplaced = dict(json.loads(valid), task="P2-987")
    state.write_text(json.dumps(misplaced), encoding="utf8")
    before = snapshot(root)
    ws("task", "fail", task, "wrong task", code=1)
    check(before == snapshot(root), "mismatched checkpoint changed")
    state.write_bytes(valid)
    ws("task", "review", task, "premature", code=1)
    ws("task", "accept", task, "premature", code=1)
    for _ in range(3):
        ws("task", "fail", task, "fixture failure")
    before = snapshot(root)
    report = ws("run", "handoff", task)
    ws("plan", task, task, code=2)
    plan = ws("plan", task, "P2-987")
    check(
        "blocked" in plan
        and "ready" in plan
        and "Test day" in plan
        and "P0-001" not in plan
        and "fixture failure" not in plan,
        "selected daily plan",
    )
    check(
        all(s in report for s in ("blocked", "Test day", "fixture failure", "resume")),
        "handoff",
    )
    check(before == snapshot(root), "handoff changed files")
    ws("task", "verify", task, "premature", code=1)
    ws("task", "resume", task, "fixture resolved")
    ws("task", "verify", task, "fixture passed")
    check("review" in ws("task", "next", task), "review step")
    ws("task", "review", task, "fixture reviewed")
    check("awaiting-acceptance" in ws("task", "show", task), "acceptance gate")
    ws("task", "accept", task, "fixture owner approved")
    check("accepted" in ws("plan", task), "recorded acceptance")
    ws("task", "resume", task, "closed", code=1)
    check(original == snapshot(project), "changed dirty project")
    check(occupied.read_bytes() == saved, "overwrote existing task")
    print("PASS simulated working day, interrupted handoff and recovery")
