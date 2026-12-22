"""Local workspace command interface. All operations run from the workspace root."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks"
ID = re.compile(r"P[0-7]-[0-9]{3}")
EVENTS = {"start", "fail", "block", "resume", "verify", "review", "accept"}
NEXT = {
    "ready": "Check the baseline and start the task.",
    "working": "Inspect the diff, finish the next action and verify with evidence.",
    "blocked": "Resolve the blocker and obtain required approval before resume.",
    "verified": "Obtain independent review and record the result.",
    "awaiting-acceptance": "Stop for human acceptance.",
    "accepted": "Complete. Retain the evidence.",
}
HELP = """Usage: bash scripts/ws COMMAND
  help | status
  remote ID REVISION
  recall QUERY
  plan ID [ID ...]
  combine BASE LEFT RIGHT
  task list | task create ID TITLE
  task show ID | task next ID
  task start|fail|block|resume|verify|review|accept ID EVIDENCE
  run morning | run check | run handoff ID
Use a task ID such as P2-001. Quote titles and evidence containing spaces."""


def usage():
    print(HELP, file=sys.stderr)
    raise SystemExit(2)


def execute(*args, capture=False):
    result = subprocess.run(args, cwd=ROOT, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else None


def script(name, *args):
    execute(os.environ["WORKSPACE_BASH"], "scripts/" + name, *args)


def status():
    branch = execute("git", "rev-parse", "--abbrev-ref", "HEAD", capture=True)
    revision = execute("git", "rev-parse", "--short", "HEAD", capture=True)
    changes = execute("git", "status", "--porcelain", capture=True)
    print(branch, revision, "dirty" if changes else "clean", flush=True)
    script("health-check.sh")


def checkpoint(task, event="status", evidence=""):
    data = execute(sys.executable, "-B", "scripts/checkpoint.py", task, event, "--", evidence,
                   capture=True)
    state = json.loads(data)
    if not isinstance(state, dict) or state.get("task") != task or state.get("stage") not in NEXT:
        raise ValueError("Invalid checkpoint for " + task)
    return state


def record(task):
    if not ID.fullmatch(task):
        usage()
    path = TASKS / (task + ".md")
    if TASKS.resolve() != TASKS or path.is_symlink() or path.resolve() != path:
        raise ValueError("Unsafe task path")
    return path


def list_tasks():
    if not TASKS.is_dir() or TASKS.resolve() != TASKS:
        raise ValueError("Missing or unsafe tasks directory")
    for path in sorted(TASKS.glob("*.md")):
        task = path.stem
        if ID.fullmatch(task):
            text = record(task).read_text(encoding="utf8")
            stage = checkpoint(task)["stage"]
            print(task, stage, text.partition("\n")[0].lstrip("# "))


def task_command(action, task, *values):
    path = record(task)
    if action == "create" or action in EVENTS:
        if len(values) != 1 or not values[0].strip() or len(values[0].splitlines()) != 1:
            usage()
    elif values or action not in {"show", "next", "handoff"}:
        usage()
    if action == "create":
        if checkpoint(task)["stage"] != "ready":
            raise ValueError("Existing checkpoint for " + task)
        template = (ROOT / "templates/task.md").read_text(encoding="utf8")
        with path.open("x", encoding="utf8") as out:
            out.write("# " + values[0].strip() + "\n" + template.partition("\n")[2])
        print("Created", path.relative_to(ROOT))
        return
    if not path.is_file():
        raise ValueError("Missing task " + task)
    state = checkpoint(task, action, values[0]) if action in EVENTS else checkpoint(task)
    if action in {"show", "handoff"}:
        print(path.read_text(encoding="utf8"))
        print(json.dumps(state, indent=2, ensure_ascii=False))
    print(task, state["stage"], NEXT[state["stage"]])


def daily_plan(tasks):
    if not tasks or len(tasks) != len(set(tasks)):
        usage()
    groups = {stage: [] for stage in ("working", "ready", "verified", "blocked",
                                      "awaiting-acceptance", "accepted")}
    for task in tasks:
        title = record(task).read_text(encoding="utf8").partition("\n")[0].lstrip("# ")
        groups[checkpoint(task)["stage"]].append(f"- {task} {title}")
    from datetime import date
    print("# Daily plan", date.today())
    for stage, lines in groups.items():
        if lines:
            print("##", stage, NEXT[stage])
            print(*lines, sep="\n")


def main(args):
    match args:
        case ["combine", base, left, right]:
            from combine import combine
            combine(ROOT, base, left, right)
        case ["plan", *tasks]:
            daily_plan(tasks)
        case ["recall", query]:
            if not query.strip() or len(query.splitlines()) != 1:
                usage()
            execute("git", "grep", "--untracked", "--no-color", "-n", "-i", "-F",
                    "-e", query, "--", "knowledge/*.md")
        case ["remote", task, revision]:
            if not ID.fullmatch(task) or not re.fullmatch("[a-f0-9]{40}", revision):
                usage()
            if revision != execute("git", "rev-parse", "HEAD", capture=True):
                raise ValueError("Revision changed. Review the current commit.")
            raw = subprocess.check_output(["git", "show", f"{revision}:tasks/{task}.md"], cwd=ROOT)
            title = raw.partition(b"\n")[0].decode("utf8").rstrip("\r")
            if not title.startswith("# ") or not title[2:].strip():
                raise ValueError("Missing task heading")
            print(task, revision, json.dumps(title[:160]))
        case [] | ["help" | "--help" | "-h"]:
            print(HELP)
        case ["status"]:
            status()
        case ["task", "list"]:
            list_tasks()
        case ["task", action, task, *values] if action != "handoff":
            task_command(action, task, *values)
        case ["run", "morning"]:
            status()
            list_tasks()
        case ["run", "check"]:
            script("verify.sh", "preflight")
            script("verify.sh", "acceptance")
        case ["run", "handoff", task]:
            task_command("handoff", task)
        case _:
            usage()


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except subprocess.CalledProcessError:
        sys.exit(1)
    except (OSError, ValueError) as error:
        sys.exit(f"ws: {error}")
