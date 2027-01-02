"""Local workspace command interface. All operations run from the workspace root."""

import difflib
import io
import json
import os
import re
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from cli_help import COMMANDS, catalog, completion, help_text
from skills import (
    list_skills,
    scaffold_skill,
    skill_inventory_summary,
    validate_skills,
)
from skills import load_registry as load_skills_registry
from task_state import (
    NEXT,
    PHASE_ID,
    SHA40,
    TaskId,
    discover_tasks,
    guidance,
    load_checkpoint,
    load_registry,
    parse_checkpoint,
    registered_repos,
    resolve_task,
)
from task_state import TASK_ID as ID
from ws_io import git_run

ROOT = Path(__file__).resolve().parents[1]
JSON_MODE = False
CURRENT: list[str] = []


def skill_inventory(root):
    return skill_inventory_summary(root)


def guard_command(subargs):
    from guard import format_guard_report, run_guard

    mode = "default"
    mode_set = False
    base_ref = None
    repo_override = None
    task = None
    pr_title = None
    pr_body = None
    branch_override = None
    allow_default_branch = False
    idx = 0
    while idx < len(subargs):
        flag = subargs[idx]
        if flag in ("--staged", "--delivery", "--pr", "--merge"):
            if mode_set:
                usage()
            mode = flag.lstrip("-")
            mode_set = True
        elif flag == "--allow-default-branch":
            allow_default_branch = True
        elif flag == "--pr-env":
            pr_title = os.environ.get("WS_PR_TITLE") or pr_title
            pr_body = os.environ.get("WS_PR_BODY") or pr_body
            branch_override = os.environ.get("WS_BRANCH_NAME") or branch_override
        elif flag == "--branch" and idx + 1 < len(subargs):
            idx += 1
            branch_override = subargs[idx]
        elif flag == "--base" and idx + 1 < len(subargs):
            idx += 1
            base_ref = subargs[idx]
        elif flag == "--repo" and idx + 1 < len(subargs):
            idx += 1
            repo_override = subargs[idx]
        elif flag == "--task" and idx + 1 < len(subargs):
            idx += 1
            task = short_id(subargs[idx])
        elif flag == "--pr-title" and idx + 1 < len(subargs):
            idx += 1
            pr_title = subargs[idx]
        elif flag == "--pr-body" and idx + 1 < len(subargs):
            idx += 1
            body_arg = subargs[idx]
            if body_arg == "-":
                pr_body = sys.stdin.read()
            else:
                body_path = Path(body_arg)
                if not body_path.is_file():
                    raise ValueError(f"Missing PR body file: {body_arg}")
                pr_body = body_path.read_text(encoding="utf8")
        else:
            usage()
        idx += 1

    if repo_override:
        candidate = Path(repo_override)
        target_repo = (
            candidate.resolve()
            if candidate.is_absolute()
            else (ROOT / candidate).resolve()
        )
    else:
        ctx = context()
        if ctx["kind"] == "registered":
            target_repo = ROOT / ctx["project"]
        elif ctx["kind"] == "workspace":
            target_repo = ROOT
        elif ctx["kind"] == "unregistered" and ctx["repository"]:
            target_repo = Path(ctx["repository"])
        else:
            target_repo = ROOT

    report = run_guard(
        ROOT,
        mode=mode,
        repo=target_repo,
        base_ref=base_ref,
        task=task,
        pr_title=pr_title,
        pr_body=pr_body,
        allow_default_branch=allow_default_branch,
        branch_override=branch_override,
    )
    print(format_guard_report(report))
    return report


def skills_command(subargs):
    if not subargs or subargs == ["list"]:
        rows = list_skills(ROOT)
        for row in rows:
            cmds = ", ".join(f"/{c}" for c in row["commands"]) or "-"
            role = row["role"] or "-"
            adapters = row["adapters"]
            coverage = (
                "/".join(
                    label
                    for label, ok in (
                        ("codex", adapters["codex"]),
                        ("claude", adapters["claude"]),
                        ("opencode", adapters["opencode"]),
                    )
                    if ok
                )
                or "auto"
            )
            print(
                f"{row['id']:<18} {row['invocation']:<9} {row['access']:<10} "
                f"{row['execution']:<10} role={role:<16} cmds={cmds:<24} adapters={coverage}"
            )
        return {"skills": rows}
    if subargs == ["check"]:
        errors = validate_skills(ROOT)
        if errors:
            for item in errors:
                print(f"FAIL {item}", file=sys.stderr)
            raise ValueError(f"{len(errors)} skill validation error(s)")
        registry = load_skills_registry(ROOT)
        print(
            f"OK skills registry and client adapters "
            f"({len(registry['skills'])} skills, {len(registry['commands'])} commands)"
        )
        return {
            "skills": len(registry["skills"]),
            "commands": len(registry["commands"]),
            "errors": [],
        }
    if subargs[0] == "new" and len(subargs) >= 2:
        name = subargs[1]
        invocation = "explicit"
        access = "read-only"
        execution = "current"
        role = None
        description = ""
        idx = 2
        while idx < len(subargs):
            flag = subargs[idx]
            if flag == "--explicit":
                invocation = "explicit"
            elif flag == "--automatic":
                invocation = "automatic"
            elif flag == "--read-only":
                access = "read-only"
            elif flag == "--read-write":
                access = "read-write"
            elif flag == "--current":
                execution = "current"
            elif flag == "--background":
                execution = "background"
            elif flag == "--role" and idx + 1 < len(subargs):
                idx += 1
                role = subargs[idx]
            elif flag == "--description" and idx + 1 < len(subargs):
                idx += 1
                description = subargs[idx]
            else:
                usage()
            idx += 1
        if not description:
            usage()
        result = scaffold_skill(
            ROOT,
            name,
            description=description,
            invocation=invocation,
            access=access,
            execution=execution,
            role=role,
        )
        print("Created skill", result["skill"])
        for rel in result["created"]:
            print(" ", rel)
        print("Updated", result["registry"])
        return result
    usage()


TASKS = ROOT / "tasks"
EVENTS = {"start", "fail", "block", "resume", "verify", "review", "accept"}
GROUPS = (*NEXT, "delivered", "recover", "review-needed")
VERSION = "2.2.0"
ALIASES = {
    "tasks": ["task", "list"],
    "morning": ["run", "morning"],
    "check": ["run", "check"],
    "handoff": ["run", "handoff"],
    "start": ["task", "start"],
    "blocked": ["task", "block"],
    "done": ["task", "verify"],
}
HELP = """Usage: ws [--json] COMMAND   (or bash scripts/ws COMMAND)
  morning | tasks | projects | doctor | housekeeping [--remote] | version
  add TITLE | start ID EVIDENCE | blocked ID REASON | done ID EVIDENCE
  debt | map [TOPIC] | impact [--base SHA] | check --changed [--base SHA]
  lint | types | test | check [--project ID] | guard [--staged|--delivery|--pr|--merge] [--base REF] [--repo PATH]
  handoff ID | visibility ID | brief [--base REF]
  context | commands | deliver | skills [list | check | new NAME ...]
  help TOPIC | completion bash|powershell
  help | status
  remote ID REVISION
  recall QUERY
  plan ID [ID ...]
  combine BASE LEFT RIGHT
  task list | task create ID TITLE
  task show ID | task next ID
  task start|fail|block|resume|verify|review|accept ID EVIDENCE
  run morning | run check | run handoff ID
Use a task ID such as P2-001 or OSRS-005. Quote titles and evidence containing spaces."""


def usage():
    if CURRENT and CURRENT[0] not in COMMANDS:
        suggestion = difflib.get_close_matches(CURRENT[0], COMMANDS, n=1)
        print(
            "Unknown command." + (f" Try ws {suggestion[0]}." if suggestion else ""),
            file=sys.stderr,
        )
    print(
        help_text(CURRENT[0]) if CURRENT and CURRENT[0] in COMMANDS else HELP,
        file=sys.stderr,
    )
    raise SystemExit(2)


def execute(*args, capture=False):
    result = subprocess.run(
        args,
        cwd=ROOT,
        check=True,
        text=True,
        encoding="utf8",
        stderr=subprocess.PIPE if JSON_MODE else None,
        stdout=subprocess.PIPE if capture or JSON_MODE else None,
    )
    if JSON_MODE and not capture:
        print(result.stdout, end="")
    return result.stdout.strip() if capture else None


def script(name, *args):
    execute(sys.executable, "-B", str(ROOT / name), *args)


def status():
    data = context()
    print(
        data["branch"],
        data["revision"][:7],
        "dirty" if data["dirty"] else "clean",
        flush=True,
    )
    script("scripts/health_check.py")
    return {**data, "healthy": True}


def checkpoint(task, event="status", evidence=""):
    if event == "status":
        return load_checkpoint(ROOT, task)
    data = execute(
        sys.executable,
        "-B",
        "scripts/checkpoint.py",
        task,
        event,
        "--",
        evidence,
        capture=True,
    )
    return parse_checkpoint(TaskId(task), json.loads(data))


def record_with_repo(task):
    if not ID.fullmatch(task):
        usage()
    resolved = resolve_task(ROOT, task)
    if resolved is not None:
        return resolved
    path = TASKS / (task + ".md")
    if TASKS.resolve() != TASKS or path.is_symlink() or path.resolve() != path:
        raise ValueError("Unsafe task path")
    return path, "."


def task_summary(task, path=None, owner_repo=None):
    if path is None or owner_repo is None:
        path, owner_repo = record_with_repo(task)
    result = guidance(path, checkpoint(task), root=ROOT, default_repo=owner_repo)
    result["title"] = result["record"].partition("\n")[0].lstrip("# ")
    return {
        key: result[key]
        for key in (
            "id",
            "title",
            "stage",
            "group",
            "next",
            "outcome",
            "repository",
            "checkpoint_present",
        )
    }


def task_rows(details=False):
    for task, path, owner_repo in discover_tasks(ROOT):
        yield (
            guidance(path, checkpoint(task), root=ROOT, default_repo=owner_repo)
            if details
            else task_summary(task, path, owner_repo)
        )


def list_tasks(include_all=False):
    rows = [
        row
        for row in task_rows()
        if include_all or row["group"] not in {"accepted", "delivered"}
    ]
    for row in rows:
        print(row["id"], row["group"], row["title"])
    return rows


def task_command(action, task, *values):
    path, owner_repo = record_with_repo(task)
    if action == "create" or action in EVENTS:
        if (
            len(values) != 1
            or not values[0].strip()
            or len(values[0].splitlines()) != 1
        ):
            usage()
    elif values or action not in {"show", "next", "handoff"}:
        usage()
    if action == "create":
        if resolve_task(ROOT, task) is not None:
            raise ValueError("Task already exists: " + task)
        if checkpoint(task)["stage"] != "ready":
            raise ValueError("Existing checkpoint for " + task)
        template = (ROOT / "templates/task.md").read_text(encoding="utf8")
        with path.open("x", encoding="utf8") as out:
            out.write("# " + values[0].strip() + "\n" + template.partition("\n")[2])
        print("Created", path.relative_to(ROOT))
        return {"id": task, "stage": "ready", "path": path.relative_to(ROOT).as_posix()}
    if not path.is_file():
        raise ValueError("Missing task " + task)
    state = (
        checkpoint(task, action, values[0]) if action in EVENTS else checkpoint(task)
    )
    result = guidance(path, state, root=ROOT, default_repo=owner_repo)
    if action in {"show", "handoff"}:
        print(result["record"])
        if result["handoff"] is not None:
            print(result["handoff"])
        if result["checkpoint_present"]:
            print(json.dumps(state, indent=2, ensure_ascii=False))
        else:
            print("No local checkpoint.")
    else:
        for key in ("record", "handoff", "history"):
            del result[key]
    print(task, result["group"], result["next"])
    return result


def short_id(value):
    return f"P0-{int(value):03d}" if re.fullmatch("[0-9]{1,3}", value) else value


def add_task(title):
    backlog = (ROOT / "planning/backlog.md").read_text(encoding="utf8")
    reserved = set(re.findall(r"\bP0-[0-9]{3}\b", backlog))
    for number in range(1, 1000):
        task = short_id(str(number))
        if (
            task not in reserved
            and not record_with_repo(task)[0].exists()
            and not (ROOT / "scratch/runs" / task).exists()
        ):
            return task_command("create", task, title)
    raise ValueError("P0 queue full. Use ws task create with an unused full ID.")


def daily_plan(tasks):
    if not tasks or len(tasks) != len(set(tasks)):
        usage()
    groups: dict[str, list[str]] = {stage: [] for stage in GROUPS}
    for task in tasks:
        row = task_summary(task)
        groups[row["group"]].append(f"- {task} {row['title']} — {row['next']}")
    from datetime import datetime

    today = datetime.now().astimezone().date()
    print("# Daily plan", today)
    for stage, lines in groups.items():
        if lines:
            print("##", stage)
            print(*lines, sep="\n")
    return {"date": today.isoformat(), "groups": groups}


def workspace_dirty():
    # A shared Windows/WSL index can report a size change for identical normalized text.
    for flags in (("--cached",), ()):
        result = git_run(
            ROOT,
            "-c",
            "core.safecrlf=false",
            "diff",
            "--quiet",
            "--no-ext-diff",
            "--no-textconv",
            *flags,
            text=False,
        )
        if result.returncode == 1:
            return True
        result.check_returncode()
    return bool(
        execute("git", "ls-files", "-z", "--others", "--exclude-standard", capture=True)
    )


def context():
    caller = Path(os.environ.get("WS_CALLER") or os.getcwd())
    result = git_run(ROOT, "-C", str(caller), "rev-parse", "--show-toplevel")
    repo = Path(result.stdout.strip()).resolve() if result.returncode == 0 else None
    projects = registered_repos(ROOT)
    active = next((p for p in projects if repo == ROOT / p), None)
    kind = (
        "registered"
        if active
        else "workspace"
        if repo == ROOT
        else "unregistered"
        if repo
        else "outside"
    )
    return {
        "workspace": str(ROOT),
        "kind": kind,
        "project": active,
        "projects": projects,
        "repository": str(repo) if repo else None,
        "branch": execute("git", "rev-parse", "--abbrev-ref", "HEAD", capture=True),
        "revision": execute("git", "rev-parse", "HEAD", capture=True),
        "dirty": workspace_dirty(),
    }


def dashboard():
    data = context()
    health = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/health_check.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    data["healthy"] = health.returncode == 0
    stages = [row["group"] for row in task_rows()]
    data["tasks"] = {stage: stages.count(stage) for stage in GROUPS}
    data["decisions"] = len(list((ROOT / "knowledge/decisions").glob("*.md")))
    color = sys.stdout.isatty() and "NO_COLOR" not in os.environ
    label = "Passing" if data["healthy"] else "Needs attention (ws doctor)"
    if color:
        label = ("\033[32m" if data["healthy"] else "\033[31m") + label + "\033[0m"
    print(
        f"Workspace  {ROOT.name}   {data['branch']}   {data['revision'][:7]}",
        "dirty" if data["dirty"] else "clean",
    )
    print("Health    ", label)
    print(
        "Context   ",
        data["kind"],
        data["project"]
        or (data["repository"] if data["kind"] == "unregistered" else ""),
    )
    print(
        f"Projects   {len(data['projects'])} registered   Decisions   {data['decisions']}"
    )
    print(
        "Tasks     ",
        "   ".join(f"{n} {stage}" for stage, n in data["tasks"].items() if n) or "none",
    )
    print("Usage: ws morning | ws tasks | ws projects | ws recall QUERY | ws help")
    return data


def maintenance_projects():
    return [(".", "origin", "main"), *load_registry(ROOT)]


def accepted(task):
    return ID.fullmatch(task) and checkpoint(task)["stage"] == "accepted"


def main(args):
    if not args:
        return dashboard()
    if args[0] in ("map", "impact") or args[:2] == ["check", "--changed"]:
        from impact import inspect

        if context()["kind"] != "workspace":
            raise ValueError("Run workspace impact checks from the workspace checkout")
        options = args[2:] if args[0] == "check" else args[1:]
        if options and not (
            args[0] == "map"
            and len(options) == 1
            or args[0] != "map"
            and len(options) == 2
            and options[0] == "--base"
        ):
            usage()
        report = inspect(ROOT, args[0], options[-1] if options else None)
        for key, value in report.items():
            print(key, json.dumps(value))
        return report
    if args[0] in ("lint", "types", "test") or (args[0] == "check" and len(args) > 1):
        from lifecycle import record_verification_receipt
        from verification_engine import parse_engine_args, run_verification

        try:
            project, engine = parse_engine_args(args)
        except ValueError:
            usage()
        report = run_verification(
            ROOT,
            context(),
            args[0],
            project=project,
            engine=engine,
            verbose=not JSON_MODE,
        )
        engine_label = f" [{engine}]" if engine != "native" else ""
        print(f"{report['target']} {args[0]}{engine_label} {report['status']}")
        for item in report["checks"]:
            print(item["status"], *item["command"])
        if report.get("engine") == "shadow":
            match_label = "match" if report.get("shadow_match") else "MISMATCH"
            print(
                f"shadow {match_label}: native={report.get('native_status')} "
                f"hobglobin={report.get('hobglobin_status')}"
            )
        if report["status"] == "passed" and report.get("executed_count", 0) > 0:
            repo_rel = "." if report["target"] == "." else "repo/" + report["target"]
            try:
                record_verification_receipt(
                    ROOT,
                    repository=repo_rel,
                    action=args[0],
                    status=report["status"],
                    code=report["code"],
                    executed_count=report["executed_count"],
                )
            except (OSError, ValueError):
                pass
        return report
    if args[0] in ALIASES:
        args = ALIASES[args[0]] + args[1:]
    match args:
        case ["add", title]:
            return add_task(title)
        case ["help", topic] if topic in COMMANDS:
            print(help_text(topic))
        case ["completion", shell] if shell in {"bash", "powershell"}:
            print(completion(shell))
        case ["commands"]:
            for key in COMMANDS:
                print(key, *COMMANDS[key])
            return {
                "commands": catalog(),
                "events": sorted(EVENTS),
                "stages": NEXT,
                "groups": GROUPS,
            }
        case ["visibility", task]:
            from visibility import visibility_snapshot

            resolved = short_id(task)
            view = visibility_snapshot(ROOT, resolved)
            state_label = "BLOCKED" if view["blocked"] else view["stage"]
            print(f"{view['task']} [{view['repository']}] {state_label}")
            for blocker in view["blockers"]:
                print("-", blocker)
            return view
        case ["brief"] | ["brief", "--base", _]:
            from pr_brief import build_branch_brief

            ctx = context()
            if ctx["kind"] == "registered":
                target_repo = ROOT / ctx["project"]
            elif ctx["kind"] == "workspace":
                target_repo = ROOT
            else:
                raise ValueError(
                    "Run ws brief from the workspace or a registered project checkout"
                )
            base_ref = args[2] if len(args) == 3 else "origin/main"
            result = build_branch_brief(target_repo, base_ref)
            print(result["markdown"], end="")
            return result
        case ["deliver"]:
            skill = (ROOT / ".agents/skills/deliver/SKILL.md").read_text(
                encoding="utf8"
            )
            print(skill)
            return {"skill": "deliver", "instructions": skill}
        case ["skills", *subargs]:
            return skills_command(subargs)
        case ["guard", *subargs]:
            return guard_command(subargs)
        case ["version" | "--version"]:
            print("ws", VERSION)
            return {"version": VERSION}
        case ["projects"] | ["context"]:
            data = context()
            if args[0] == "projects":
                for project in data["projects"]:
                    print("*" if data["project"] == project else "-", project)
            else:
                for key, value in data.items():
                    print(key, value)
            return data
        case ["housekeeping"] | ["housekeeping", "--remote"]:
            from housekeeping import report

            execute(
                sys.executable,
                "-B",
                str(ROOT / "scripts/health_check.py"),
                capture=True,
            )
            return report(
                ROOT,
                maintenance_projects(),
                accepted,
                "--remote" in args,
                task_rows(True),
            )
        case ["debt"]:
            from debt import summary

            return summary(ROOT, context()["projects"])
        case ["doctor"]:
            from action_checks import warnings_for
            from maintenance import gh_status, git_warnings, record_warnings

            print("Python", sys.version.split()[0], flush=True)
            execute("git", "--version")
            print(gh_status(), flush=True)
            print(skill_inventory(ROOT), flush=True)
            for name, remote, branch in maintenance_projects():
                repo = ROOT / name
                if (repo / ".git").exists() and repo.resolve() == repo:
                    for warning in warnings_for(repo):
                        print(f"WARN {name}/{warning}", flush=True)
                    for warning in git_warnings(repo, remote + "/" + branch):
                        print(f"WARN {name} {warning}", flush=True)
            for warning in record_warnings(ROOT, accepted):
                print(f"WARN {warning}", flush=True)
            script("tests/integration/verify.py", "preflight")
        case ["combine", base, left, right]:
            from combine import combine

            return combine(ROOT, base, left, right)
        case ["plan", *tasks]:
            return daily_plan([short_id(task) for task in tasks])
        case ["recall", query]:
            if not query.strip() or len(query.splitlines()) != 1:
                usage()
            execute(
                "git",
                "grep",
                "--untracked",
                "--no-color",
                "-n",
                "-i",
                "-F",
                "-e",
                query,
                "--",
                "knowledge/*.md",
            )
        case ["remote", task, revision]:
            if not PHASE_ID.fullmatch(task) or not SHA40.fullmatch(revision):
                usage()
            if revision != execute("git", "rev-parse", "HEAD", capture=True):
                raise ValueError("Revision changed. Review the current commit.")
            raw = subprocess.check_output(
                ["git", "show", f"{revision}:tasks/{task}.md"],
                cwd=ROOT,
                stderr=subprocess.PIPE if JSON_MODE else None,
            )
            title = raw.partition(b"\n")[0].decode("utf8").rstrip("\r")
            if not title.startswith("# ") or not title[2:].strip():
                raise ValueError("Missing task heading")
            print(task, revision, json.dumps(title[:160]))
            return {"id": task, "revision": revision, "title": title[:160]}
        case ["help" | "--help" | "-h"]:
            print(HELP)
        case ["status"]:
            return status()
        case ["task", "list"]:
            return list_tasks(False)
        case ["task", "list", "--all"]:
            return list_tasks(True)
        case ["task", action, task, *values] if action != "handoff":
            return task_command(action, short_id(task), *values)
        case ["run", "morning"]:
            return {"context": status(), "tasks": list_tasks()}
        case ["run", "check"]:
            from lifecycle import record_verification_receipt

            script("tests/integration/verify.py", "preflight")
            script("tests/integration/verify.py", "acceptance")
            try:
                record_verification_receipt(
                    ROOT,
                    repository=".",
                    action="check",
                    status="passed",
                    code=0,
                    executed_count=2,
                )
            except (OSError, ValueError):
                pass
        case ["run", "handoff", task]:
            return task_command("handoff", short_id(task))
        case _:
            usage()


def run():
    try:
        data = main(CURRENT)
        if (
            isinstance(data, dict)
            and "code" in data
            and ("checks" in data or "findings" in data)
        ):
            return data["code"], data
        return 0, data
    except subprocess.CalledProcessError as error:
        if JSON_MODE and error.stdout:
            print(error.stdout, file=sys.stderr)
        if error.stderr:
            print(
                error.stderr.decode(errors="replace")
                if isinstance(error.stderr, bytes)
                else error.stderr,
                file=sys.stderr,
            )
        elif CURRENT[:1] == ["recall"]:
            print("No matching knowledge notes.", file=sys.stderr)
        elif CURRENT[:1] in (["doctor"], ["status"], ["housekeeping"]):
            print(
                "Check the registry and restore missing clones. See README.md.",
                file=sys.stderr,
            )
    except (OSError, ValueError, TypeError) as error:
        print(f"ws: {error}", file=sys.stderr)
    except SystemExit as error:
        return error.code, None
    return 1, None


if __name__ == "__main__":
    JSON_MODE = sys.argv[1:2] == ["--json"]
    CURRENT = sys.argv[2:] if JSON_MODE else sys.argv[1:]
    if JSON_MODE:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code, data = run()
        if data is None and not code:
            data = {"output": out.getvalue().strip()}
        print(
            json.dumps(
                {
                    "schema": 1,
                    "ok": code == 0,
                    "code": code,
                    "data": data,
                    "error": (out.getvalue() + err.getvalue()).strip()
                    if code
                    else None,
                }
            )
        )
    else:
        code, _ = run()
    sys.exit(code)
