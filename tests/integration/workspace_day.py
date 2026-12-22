"""Exercise the public CLI in separate processes inside the disposable clone."""
import json
import subprocess


def invoke(root, env, *args, code=0):
    proc = subprocess.run([env.get("WORKSPACE_BASH", "bash"), str(root / "scripts/ws"), *args],
                          cwd=root / "tasks", env=env, capture_output=True, text=True)
    if proc.returncode != code:
        raise SystemExit(f"FAIL ws {args} expected {code}, got {proc.returncode}: {proc.stdout}{proc.stderr}")
    return proc.stdout + proc.stderr


def check(ok, label):
    if not ok:
        raise SystemExit("FAIL ws " + label)


def command_contract(root, env, snapshot):
    before = snapshot(root)
    for args in [(), ("help",), ("-h",), ("--help",)]:
        check("Usage" in invoke(root, env, *args), "help")
    for args in [("unknown",), ("status", "extra"), ("run", "echo"),
                 ("task", "create", "../escape", "bad")]:
        invoke(root, env, *args, code=2)
    result = invoke(root, env, "status", code=1)
    check("Missing standalone clone" in result and "clean" in result, "missing clone")
    invoke(root, env, "run", "morning", code=1)
    check(snapshot(root) == before, "inspection modified files")
    print("PASS ws usage, failure codes and read-only status", flush=True)


def working_day(root, env, snapshot, project):
    def ws(*args, code=0):
        return invoke(root, env, *args, code=code)

    occupied = root / "tasks/P2-987.md"
    if not occupied.exists():
        occupied.write_text("# Existing task\n", encoding="utf8")
    saved = occupied.read_bytes()
    task = next(name for n in range(8000)
                if (name := f"P{n // 1000}-{n % 1000:03d}") != "P0-001"
                and not (root / "tasks" / (name + ".md")).exists())
    before = snapshot(root)
    morning = ws("run", "morning")
    check("main" in morning and "dirty" in morning and "OK repo/" in morning, "morning")
    check(before == snapshot(root), "morning changed files")
    original = snapshot(project)
    ws("task", "show", task, code=1)
    ws("task", "create", task, "Test day")
    ws("task", "create", task, "Overwrite", code=1)
    check("Test day" in ws("task", "list") and "dirty" in ws("status"), "created task")
    ws("task", "start", task, "--help")
    check("--help" in ws("task", "show", task), "leading dash evidence")
    state = root / "scratch/runs" / task / "state.json"
    valid = state.read_bytes()
    misplaced = dict(json.loads(valid), task="P2-987")
    state.write_text(json.dumps(misplaced), encoding="utf8")
    before = snapshot(root)
    ws("task", "fail", task, "wrong task", code=1)
    check(before == snapshot(root), "mismatched checkpoint changed")
    state.write_bytes(valid)
    ws("task", "review", task, "premature", code=1)
    for _ in range(3):
        ws("task", "fail", task, "fixture failure")
    before = snapshot(root)
    report = ws("run", "handoff", task)
    check(all(s in report for s in ("blocked", "Test day", "fixture failure", "resume")), "handoff")
    check(before == snapshot(root), "handoff changed files")
    ws("task", "verify", task, "premature", code=1)
    ws("task", "resume", task, "fixture resolved")
    ws("task", "verify", task, "fixture passed")
    check("review" in ws("task", "next", task), "review step")
    ws("task", "review", task, "fixture reviewed")
    check("awaiting-acceptance" in ws("task", "show", task), "acceptance gate")
    check(original == snapshot(project), "changed dirty project")
    check(occupied.read_bytes() == saved, "overwrote existing task")
    print("PASS simulated working day, interrupted handoff and recovery")
