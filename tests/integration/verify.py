"""Offline integration tests. All Git writes run in a temporary directory."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
LEVELS = ["preflight", "targeted", "full", "acceptance"]


def require(ok, reason):
    if not ok:
        raise SystemExit("FAIL " + reason)


def run(cwd, *args, error=None):
    if args[0] == "bash" and os.name == "nt":
        args = (ENV["WORKSPACE_BASH"], *args[1:])
    p = subprocess.run(args, cwd=cwd, env=ENV, capture_output=True, text=True)
    output = p.stdout + p.stderr
    require(p.returncode == 0 if error is None else p.returncode != 0 and error in output,
            f"{args[0]} in {cwd.name} expected {error or 'success'}\n{output}")
    return p.stdout.strip()


def git(cwd, *args):
    return run(cwd, "git", *args)


def snapshot(root):
    return {p.relative_to(root): hashlib.sha256(p.read_bytes()).digest() if p.is_file() else None
            for p in root.rglob("*")}


def validate(root):
    # Windows temp paths can use a short alias while resolved links use long names.
    root = root.resolve()
    registry = (root / "config/repos.yaml").read_text(encoding="utf8")
    require(re.fullmatch(r"repositories:\n(?:  - path: repo/[\w][\w.-]*\n    remote: [\w][\w.-]*\n    default_branch: [\w][\w./-]*\n?)+", registry, re.ASCII),
            "registry schema")
    for path in (root / "scripts").glob("*.sh"):
        run(root, "bash", "-n", str(path))
    for name in "workspace-audit code-review session-handoff research project-bootstrap deliver".split():
        skill = root / ".agents/skills" / name / "SKILL.md"
        require(skill.is_file() and re.fullmatch(
            rf"---\nname: {name}\ndescription: [^\n:#+]+?\n---\n\s*\S[\s\S]*",
            skill.read_text(encoding="utf8")), "skill " + name)
    for path in root.rglob("*.md"):
        if path.relative_to(root).parts[0] in (".git","repo","scratch","worktrees","private"):
            continue
        body = path.read_text(encoding="utf8")
        for link in re.findall(r"\]\(([^)\n]+)\)", body):
            if link.startswith(("https://", "http://", "#")):
                continue
            dest = path.parent / link.split("#")[0]
            require(not Path(link).is_absolute() and dest.resolve().is_relative_to(root)
                    and dest.exists(), "broken link in " + path.name + " " + link)


def seed(path):
    git(path, "init", "-q", "-b", "main")
    git(path, "add", ".")
    git(path, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
        "commit", "-qm", "synthetic baseline")


def expect_invalid(root, path, data, message):
    original = path.read_bytes()
    path.write_text(data, encoding="utf8")
    try:
        validate(root)
    except SystemExit as e:
        require(message in str(e), str(e))
    else:
        raise SystemExit("FAIL missed " + message)
    finally:
        path.write_bytes(original)


def action_contract(temp):
    sys.path.insert(0, str(ROOT / "scripts"))
    from action_checks import warnings_for
    repo = temp / "actions"
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    require(not list(warnings_for(repo)), "skip missing workflows")
    workflow = workflows / "ci.yaml"
    workflow.write_text("  - uses: ./local\n  - uses: 'actions/checkout@v4'\n"
                        "  - run: |\n      uses: example/tool@main\n")
    warnings = list(warnings_for(repo))
    require(len(warnings) == 2 and "dependabot" in warnings[0]
            and "ci.yaml:2" in warnings[1], "missing coverage and floating tag")
    config = repo / ".github/dependabot.yml"
    standard = (ROOT / ".github/dependabot.yml").read_text()
    config.write_text(standard.replace("weekly", "monthly"))
    pin = "  - uses: example/tool@" + "a" * 40
    workflow.write_text(pin)
    warnings = list(warnings_for(repo))
    require(len(warnings) == 2 and "weekly" in warnings[0]
            and "comment" in warnings[1], "cadence and release comment")
    config.write_text(standard)
    workflow.write_text(pin + " # v1.2.3\n")
    require(not list(warnings_for(repo)), "compliant actions")
    print("PASS offline Actions maintenance checks", flush=True)


def maintenance_contract(root, project, other, target):
    def doctor():
        return run(root, "bash", "scripts/ws", "doctor")

    git(project, "branch", "--set-upstream-to", target)
    (other / "new file").write_bytes(b"shared")
    git(other, "add", "tracked", "new file")
    blob = git(other, "rev-parse", ":new file")
    git(other, "update-index", "--add", "--cacheinfo", f"120000,{blob},link")
    git(other, "update-index", "--force-remove", "retired")
    git(other, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
        "commit", "-qm", "upstream change")
    git(project, "update-ref", "refs/remotes/" + target, "isolated")
    git(project, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
        "commit", "--allow-empty", "-qm", "local")
    (project / "tracked").write_text("isolated edit")
    (project / "new file").write_bytes(b"shared")
    (project / "link").write_bytes(b"shared")
    git(project, "update-index", "--force-remove", "retired")
    (project / ".gitignore").write_text("retired\n")
    (project / "retired").write_text("unpublished replacement")
    task = root / "tasks/P7-999.md"
    handoff = root / "tasks/P7-999-handoff.md"
    task.write_text("# Fixture\n\nStatus: complete\n")
    handoff.write_text("# Resume")
    plan = root / "planning/fixture.md"
    plan.write_text("Review by: 2001-01-01\n")
    before = snapshot(root)
    output = doctor()
    require(before == snapshot(root), "doctor mutated fixture")
    require("'link' matches" not in output and "'retired' matches" not in output,
            "mistook symlink or ignored replacement for a duplicate")
    for message in ["diverged", "'tracked' matches " + target, "'new file' matches " + target,
                    "linked worktree isolated",
                    "P7-999-handoff.md", "fixture.md overdue"]:
        require(message in output, "missing doctor warning " + message)
    task.write_text("# Fixture\n\nStatus: active\n")
    plan.write_text("Review by: 2999-01-01\n")
    (project / "tracked").write_text("unique local work")
    git(project, "add", "tracked")
    (project / "tracked").write_text("isolated edit")
    (project / "new file").write_bytes(b"unique")
    output = doctor()
    for message in ["matches " + target, "P7-999-handoff.md", "fixture.md overdue"]:
        require(message not in output, "stale warning " + message)
    print("PASS offline maintenance warnings and recovery", flush=True)


def suite(temp, level, files):
    # Keep all Git metadata, hooks, identity and indexes independent of the host.
    for key in list(ENV):
        if key.startswith("GIT_"):
            del ENV[key]
    ENV.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file")
    source = temp / "source"
    source.mkdir()
    for rel in files:
        target = source / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    seed(source)
    root = temp / "clean workspace"
    git(temp, "clone", "-q", "--no-local", str(source), str(root))
    require(not (root / "repo").exists(), "unexpected local content")
    run(root, "bash", "scripts/bootstrap.sh")
    validate(root)
    action_contract(temp)
    from workspace_day import command_contract, working_day
    command_contract(root, ENV, snapshot)
    from cli import launcher_contract, caller_contract
    launcher_contract(root, ENV)
    before = snapshot(root)
    run(root, "bash", "scripts/bootstrap.sh")
    require(before == snapshot(root), "bootstrap changed existing state")
    print("PASS clean clone, bootstrap twice, links, skills, registry and syntax", flush=True)
    if level == "targeted":
        return

    def health(error=None):
        before = snapshot(root)
        run(root, "bash", "scripts/health-check.sh", error=error)
        require(before == snapshot(root), "health mutated fixture")

    registry = root / "config/repos.yaml"
    original = registry.read_bytes()
    health("Missing standalone clone")
    registry.write_text("repositories:\n  - path: repo/../escape\n", encoding="utf8")
    health("Registry path")
    registry.write_bytes(original)
    projects = re.findall(r"  - path: (.+)\n    remote: (.+)\n    default_branch: (.+)",
                          registry.read_text(encoding="utf8"))
    require(projects, "registry empty")
    for rel, remote, branch in projects:
        project = root / rel
        project.mkdir()
        (project / "tracked").write_text("initial")
        (project / "retired").write_text("initial")
        seed(project)
        git(project, "remote", "add", remote, "https://example.invalid/fixture")
        git(project, "update-ref", f"refs/remotes/{remote}/{branch}", "HEAD")
        (project / "tracked").write_text("modified")
        (project / "untracked").write_text("keep")
    health()
    other = root / "worktrees/isolated"
    git(project, "worktree", "add", "-q", "-b", "isolated", str(other))
    (other / "tracked").write_text("isolated edit")
    require((project / "tracked").read_text() == "modified", "worktree leak")
    for name in [".env", ".env.dev", "credentials.json", "secrets.txt", "test.key",
                 "private/note", "scratch/test", "config/local.yaml", "test.pem"]:
        (root / name).write_text("synthetic")
    (root / ".env.example").write_text("public placeholder")
    before = snapshot(root)
    project_before = snapshot(project)
    run(root, "bash", "scripts/bootstrap.sh")
    require(snapshot(root) == before, "bootstrap overwrote local data")
    health()
    git(root, "add", "-A")
    require(git(root, "diff", "--cached", "--name-only") == ".env.example", "unsafe staging")
    require(json.loads(run(root, "bash", "scripts/ws", "--json", "context"))["data"]["dirty"],
            "staged-only workspace change hidden")
    require(snapshot(project) == project_before,
            "project changed")
    print("PASS registry failure cases, read-only health, isolation and staging", flush=True)
    maintenance_contract(root, project, other, f"{remote}/{branch}")
    if level != "acceptance":
        return
    ignore = root / ".gitignore"
    rules = ignore.read_bytes()
    ignore.write_text(ignore.read_text().replace("/private/", ""))
    health("private exposed")
    ignore.write_bytes(rules)
    for rel in ["README.md", "tasks/test.md", "research/test.md"]:
        doc = root / rel
        if not doc.exists():
            doc.write_text("fixture")
        expect_invalid(root, doc, "[bad](absent.md)", "broken link")
    expect_invalid(root, root / ".agents/skills/research/SKILL.md", "bad", "skill research")
    def event(action, error=None):
        result = run(root, sys.executable, "scripts/checkpoint.py", "P0-001",
                     action, "fixture", error=error)
        if not error:
            return json.loads(result)["stage"]
    require(event("start") == "working", "start")
    (root / "scratch/runs/P0-001/state.tmp").write_text("interrupted write")
    event("review", "Invalid transition")
    require([event("fail") for _ in range(3)] == ["working","working","blocked"], "retry limit")
    event("verify", "Invalid transition")
    require(event("status") == "blocked", "lost block")
    require(event("resume") == "working" and event("verify") == "verified"
            and event("review") == "awaiting-acceptance", "recovery")
    print("PASS negative controls, retry cap, restart and review gate")
    working_day(root, ENV, snapshot, project)
    caller_contract(root, ENV, project, snapshot)
    from parallel_day import parallel_day
    parallel_day(root, ENV, git, snapshot)


if __name__ == "__main__":
    level = sys.argv[1] if len(sys.argv) == 2 else "full" if len(sys.argv) == 1 else ""
    require(level in LEVELS, "expected " + "|".join(LEVELS))
    require(not git(ROOT, "rev-parse", "--show-prefix"), "workspace root")
    git(ROOT, "rev-parse", "--verify", "HEAD")
    require(not git(ROOT, "ls-files", "--", "repo","worktrees","scratch","private","local"),
            "tracked local content")
    require(not git(ROOT, "ls-files", "-ci", "--exclude-standard"), "tracked ignored files")
    print("PASS Git preflight", flush=True)
    if level == "preflight":
        run(ROOT, "bash", "scripts/health-check.sh")
        print("PASS live health")
        sys.exit()
    files = []
    for name in git(ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0"):
        if not name:
            continue
        p = Path(name)
        if p.parts[0] not in ".agents .github config scripts docs planning workflows templates tests knowledge automations tasks research".split() and name not in (
                ".gitignore",".gitattributes","README.md","AGENTS.md"):
            continue
        require((ROOT/p).resolve().is_relative_to(ROOT) and not (ROOT/p).is_symlink(), "unsafe file")
        files.append(p)
    with tempfile.TemporaryDirectory(prefix="workspace-test-") as tmp:
        suite(Path(tmp), level, files)
