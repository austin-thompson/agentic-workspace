"""Black-box checks against the copied workspace, never the user's launcher."""

import importlib.util
import json
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

from workspace_day import check, invoke


def launcher_contract(root, env):
    folder = root.parent / "launcher test"
    spec = importlib.util.spec_from_file_location(
        "setup_ws", root / "scripts/setup_ws.py"
    )
    assert spec is not None and spec.loader is not None
    setup_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup_module)
    marker = root.parent / "ownership"
    original = ["existing", str(folder), ""]
    for remove in (False, True):
        check(
            setup_module.update_path(original, folder, remove, marker) == original,
            "preserve preexisting PATH",
        )
    marker.touch()
    check(
        setup_module.update_path(original, folder, True, marker) == ["existing", ""],
        "remove owned PATH entry",
    )
    setup = [
        sys.executable,
        "-B",
        str(root / "scripts/setup_ws.py"),
        "--bin",
        str(folder),
    ]
    for _ in range(2):
        subprocess.run(setup, cwd=root.parent, env=env, check=True, capture_output=True)
    version_match = re.search(
        r'^VERSION = "(\d+\.\d+\.\d+)"',
        (root / "scripts/ws.py").read_text(encoding="utf8"),
        re.MULTILINE,
    )
    assert version_match is not None
    expected_version = version_match.group(1)
    if sys.platform == "win32":
        out = subprocess.check_output(
            ["cmd.exe", "/c", str(folder / "ws.cmd"), "version"],
            cwd=root.parent,
            env=env,
            text=True,
        )
        check(expected_version in out, "installed cmd wrapper")
        out = subprocess.check_output(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(folder / "ws.ps1"),
                "--json",
                "version",
            ],
            cwd=root.parent,
            env=env,
            text=True,
        )
        check(json.loads(out)["ok"], "PowerShell launcher")
    else:
        out = subprocess.check_output(
            [str(folder / "ws"), "version"], cwd=root.parent, env=env, text=True
        )
        check(expected_version in out, "installed wrapper")
    subprocess.run(
        setup + ["--remove"], cwd=root.parent, env=env, check=True, capture_output=True
    )
    check(not list(folder.iterdir()), "uninstall")
    (folder / "ws").write_text("unrelated")
    for extra in ([], ["--remove"]):
        attempt = subprocess.run(
            setup + extra, env=env, capture_output=True, check=False
        )
        check(
            attempt.returncode and (folder / "ws").read_text() == "unrelated",
            "launcher collision",
        )
    result = invoke(root, env)
    check(
        "Usage" in result and "Workspace" in result and "Health" in result, "dashboard"
    )
    check(expected_version in invoke(root, env, "version"), "version")
    readme = root / "README.md"
    original_bytes = readme.read_bytes()
    try:
        readme.write_bytes(
            original_bytes.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        )
        if json.loads(invoke(root, env, "--json", "context"))["data"]["dirty"]:
            changed = subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=root, env=env, text=True
            )
            raise SystemExit("FAIL ws CRLF checkout reported dirty " + changed)
        readme.write_bytes(original_bytes + b"real edit\n")
        check(
            json.loads(invoke(root, env, "--json", "context"))["data"]["dirty"],
            "real edit hidden",
        )
    finally:
        readme.write_bytes(original_bytes)
    with NamedTemporaryFile(dir=root, suffix=".txt"):
        check(
            json.loads(invoke(root, env, "--json", "context"))["data"]["dirty"],
            "untracked file hidden",
        )
    check("Python" in invoke(root, env, "doctor", code=1), "doctor")
    check(
        "Missing standalone clone" in invoke(root, env, "housekeeping", code=1),
        "housekeeping must report missing clones",
    )
    check("--remote" in invoke(root, env, "help", "housekeeping"), "housekeeping help")
    check(
        "Usage" in invoke(root, env, "housekeeping", "--delete", code=2), "report only"
    )
    check("Usage" in invoke(root, env, "help", "tasks"), "task help")
    check("tasks" in invoke(root, env, "taks", code=2), "suggestion")
    check(
        "Register-ArgumentCompleter" in invoke(root, env, "completion", "powershell"),
        "PowerShell",
    )
    script = invoke(root, env, "completion", "bash")
    check("_workspace_complete" in script, "Bash completion")
    if sys.platform != "win32":
        subprocess.run(["bash", "-n"], input=script, text=True, env=env, check=True)
    check("deliver" in invoke(root, env, "deliver"), "delivery instructions")
    catalog = json.loads(invoke(root, env, "--json", "commands"))
    check(
        {"deliver", "tasks", "add", "context", "housekeeping"}
        <= {row["name"] for row in catalog["data"]["commands"]},
        "agent discovery",
    )
    for args, code in [(("unknown",), 2), (("doctor",), 1)]:
        result = json.loads(invoke(root, env, "--json", *args, code=code))
        check(
            result["code"] == code and not result["ok"] and result["error"],
            "JSON error",
        )
    health = root / "scripts/health_check.py"
    saved = health.read_bytes()
    try:
        health.write_bytes(b"import sys\nprint('fixture-diagnostic')\nsys.exit(1)\n")
        error = json.loads(invoke(root, env, "--json", "status", code=1))["error"]
        check("fixture-diagnostic" in error, "JSON subprocess output")
    finally:
        health.write_bytes(saved)


def caller_contract(root, env, project, snapshot):
    before = snapshot(root)

    def context(cwd):
        out = subprocess.check_output(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                str(root / "scripts/ws.py"),
                "--json",
                "context",
            ],
            cwd=cwd,
            env=env,
            text=True,
        )
        return json.loads(out)["data"]

    check(context(root)["kind"] == "workspace", "root context")
    check(context(project)["kind"] == "registered", "project context")
    nested = project / "nested folder"
    nested.mkdir()
    check(context(nested)["kind"] == "registered", "nested project context")
    nested.rmdir()
    check(
        context(root / "worktrees/isolated")["kind"] == "unregistered", "other worktree"
    )
    check(context(root.parent)["kind"] == "outside", "outside context")
    listed = subprocess.check_output(
        [sys.executable, "-B", "-X", "utf8", str(root / "scripts/ws.py"), "projects"],
        cwd=project,
        env=env,
        text=True,
    )
    check(
        "* " + project.relative_to(root).as_posix() in listed.splitlines(),
        "active project",
    )
    invoke(root, env, "projects", "extra", code=2)
    check(before == snapshot(root), "context mutated workspace")

    def agent(*args, code=0):
        result = json.loads(invoke(root, env, "--json", *args, code=code))
        check(result["schema"] == 1 and result["ok"] == (code == 0), "JSON envelope")
        return result["data"]

    task = agent("add", "CLI fixture")["id"]
    check(
        task
        not in re.findall(
            r"\bP0-[0-9]{3}\b",
            (root / "planning/backlog.md").read_text(encoding="utf8"),
        ),
        "reserved backlog ID",
    )
    number = str(int(task[-3:]))
    agent("start", number, "baseline")
    agent("blocked", number, "waiting")
    agent("done", number, "too early", code=1)
    agent("task", "resume", number, "resolved")
    agent("done", number, code=2)
    check(
        agent("done", number, "verified in fixture")["stage"] == "verified",
        "review required",
    )
    agent("task", "accept", number, "skip review", code=1)
    report = agent("handoff", number)
    check(
        report["id"] == task and report["history"][-1][0] == "verify", "agent recovery"
    )
    print("PASS CLI launchers, caller context, JSON recovery and task gates")
