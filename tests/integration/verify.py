"""Offline integration tests. All Git writes run in a temporary directory."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
LEVELS = ["preflight", "targeted", "full", "acceptance"]


def require(ok, reason):
    if not ok:
        raise SystemExit("FAIL " + reason)


def run(cwd, *args, error=None):
    p = subprocess.run(
        args, cwd=cwd, env=ENV, capture_output=True, text=True, check=False
    )
    output = p.stdout + p.stderr
    require(
        p.returncode == 0 if error is None else p.returncode != 0 and error in output,
        f"{args[0]} in {cwd.name} expected {error or 'success'}\n{output}",
    )
    return p.stdout.strip()


def ws(cwd, *args, error=None):
    return run(
        cwd, sys.executable, "-B", "-X", "utf8", "scripts/ws.py", *args, error=error
    )


def git(cwd, *args):
    return run(cwd, "git", *args)


def snapshot(root):
    return {
        p.relative_to(root): hashlib.sha256(p.read_bytes()).digest()
        if p.is_file()
        else None
        for p in root.rglob("*")
    }


def validate_instructions(root):
    for name, expected in (("GEMINI.md", "@./AGENTS.md"), ("CLAUDE.md", "@AGENTS.md")):
        path = root / name
        require(
            path.is_file() and path.read_text(encoding="utf8").strip() == expected,
            "invalid instruction import " + name,
        )
    preferences = "knowledge/preferences/PREF-001-collaboration.md"
    guide = (root / "AGENTS.md").read_text(encoding="utf8")
    require(
        f"]({preferences})" in guide
        and (root / preferences).is_file()
        and "## Communication" in (root / preferences).read_text(encoding="utf8"),
        "missing collaboration preferences",
    )


def validate(root):
    # Windows temp paths can use a short alias while resolved links use long names.
    root = root.resolve()
    validate_instructions(root)
    registry = (root / "config/repos.yaml").read_text(encoding="utf8")
    require(
        re.fullmatch(
            r"repositories:\n(?:  - path: repo/[\w][\w.-]*\n    remote: [\w][\w.-]*\n    default_branch: [\w][\w./-]*\n?)+",
            registry,
            re.ASCII,
        ),
        "registry schema",
    )
    if os.name != "nt":
        for path in (root / "scripts").glob("*.sh"):
            run(root, "bash", "-n", str(path))
    manual = {
        "workspace-audit",
        "repo-audit",
        "project-bootstrap",
        "deliver",
        "simplify",
        "autopsy",
        "recall",
        "diagnose",
        "critique",
    }
    automatic = {"code-review", "session-handoff", "research"}
    discovered = {p.parent.name for p in (root / ".agents/skills").glob("*/SKILL.md")}
    for name in sorted(manual | automatic | discovered):
        require(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name), "skill name " + name)
        skill = root / ".agents/skills" / name / "SKILL.md"
        require(
            skill.is_file()
            and re.fullmatch(
                rf"---\nname: {name}\ndescription: [^\n:#+]+?\n---\n\s*\S[\s\S]*",
                skill.read_text(encoding="utf8"),
            ),
            "skill " + name,
        )
        config = skill.parent / "agents/openai.yaml"
        entry = root / ".claude/skills" / name / "SKILL.md"
        explicit = (
            config.is_file()
            and "policy:\n  allow_implicit_invocation: false\n"
            in ("\n" + config.read_text(encoding="utf8") + "\n")
        )
        if name in manual | automatic:
            require(explicit == (name in manual), "Codex invocation " + name)
        if explicit:
            header = skill.read_text(encoding="utf8").split("\n---")[0]
            require(
                entry.is_file()
                and entry.read_text(encoding="utf8").startswith(
                    header + "\ndisable-model-invocation: true\n---\n"
                )
                and f"../../../.agents/skills/{name}/SKILL.md"
                in entry.read_text(encoding="utf8"),
                "Claude invocation " + name,
            )
    dec003 = (root / "knowledge/decisions/DEC-003-skill-invocation.md").read_text(
        encoding="utf8"
    )
    auto_line = next(
        (
            line
            for line in dec003.splitlines()
            if line.startswith("- Automatic where discovered — ")
        ),
        "",
    )
    explicit_line = next(
        (line for line in dec003.splitlines() if line.startswith("- Explicit — ")),
        "",
    )
    for name in sorted(automatic):
        require(
            re.search(rf"\b{re.escape(name)}\b", auto_line),
            "DEC-003 automatic list missing " + name,
        )
    for name in sorted(manual):
        require(
            re.search(rf"\b{re.escape(name)}\b", explicit_line),
            "DEC-003 explicit list missing " + name,
        )
    expected_commands = {
        "research",
        "xreview",
        "creview",
        "deepreview",
        "diagnose",
        "critique",
    }
    command_files = {p.stem: p for p in (root / ".opencode/commands").glob("*.md")}
    require(
        expected_commands.issubset(command_files),
        "missing workspace commands "
        + str(sorted(expected_commands - set(command_files))),
    )
    for name, path in sorted(command_files.items()):
        text = path.read_text(encoding="utf8")
        parts = text.split("---\n", 2)
        require(
            len(parts) == 3 and parts[0] == "" and bool(parts[2].strip()),
            "command frontmatter " + name,
        )
        fm = parts[1]
        require(
            re.search(r"^description:\s+\S", fm, re.MULTILINE)
            and re.search(r"^agent:\s+\S", fm, re.MULTILINE)
            and re.search(r"^subagent:\s+true\s*$", fm, re.MULTILINE)
            and not re.search(r"^model:", fm, re.MULTILINE),
            "workspace command contract " + name,
        )
    for path in root.rglob("*.md"):
        if path.relative_to(root).parts[0] in (
            ".git",
            "repo",
            "scratch",
            "worktrees",
            "private",
        ):
            continue
        body = path.read_text(encoding="utf8")
        for link in re.findall(r"\]\(([^)\n]+)\)", body):
            if link.startswith(("https://", "http://", "#")):
                continue
            dest = path.parent / link.split("#")[0]
            require(
                not Path(link).is_absolute()
                and dest.resolve().is_relative_to(root)
                and dest.exists(),
                "broken link in " + path.name + " " + link,
            )
    sys.path.insert(0, str(root / "scripts"))
    from cli_help import COMMANDS

    commands_doc = (root / "docs/commands.md").read_text(encoding="utf8")
    section = commands_doc.split("## Commands and agent interface", 1)[1].split(
        "\n## ", 1
    )[0]
    table_lines = "\n".join(
        line for line in section.splitlines() if line.startswith("|")
    )
    for name in COMMANDS:
        require(
            re.search(rf"`ws (?:--json )?{re.escape(name)}\b", table_lines),
            f"docs/commands.md table missing command: ws {name}",
        )
    acceptance_doc = (root / "tests/scenarios/acceptance.md").read_text(encoding="utf8")
    require(
        "ws doctor" in acceptance_doc
        and not re.search(
            r"all (?:five|six|seven|eight|nine|\d+) workspace skills",
            acceptance_doc,
            re.IGNORECASE,
        ),
        "acceptance.md should defer skill count to ws doctor",
    )


def seed(path):
    git(path, "init", "-q", "-b", "main")
    git(path, "add", ".")
    git(
        path,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "synthetic baseline",
    )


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
    from maintenance import gh_status

    require(
        gh_status(path="") == "gh not installed (optional, for hosted PR workflows)",
        "missing gh should stay informational",
    )
    gh_bin = temp / "gh-bin"
    gh_bin.mkdir()
    empty_bin = temp / "empty-bin"
    empty_bin.mkdir()
    poison_cwd = temp / "poison-cwd"
    poison_cwd.mkdir()
    cwd_shim = poison_cwd / ("gh.cmd" if os.name == "nt" else "gh")
    cwd_shim.write_text(
        "@echo off\r\necho gh version poisoned-cwd\r\n"
        if os.name == "nt"
        else "#!/usr/bin/env sh\necho 'gh version poisoned-cwd'\n",
        encoding="utf8",
    )
    if os.name != "nt":
        cwd_shim.chmod(0o755)
    shim = gh_bin / ("gh.cmd" if os.name == "nt" else "gh")
    shim.write_text(
        "@echo off\r\nif defined GH_TOKEN exit /b 1\r\n"
        'if /i "%GH_CONFIG_DIR%"=="poison" exit /b 1\r\n'
        "echo gh version 2.99.0-fixture\r\necho https://example.invalid\r\n"
        if os.name == "nt"
        else '#!/usr/bin/env sh\n[ -z "${GH_TOKEN:-}" ] || exit 1\n'
        '[ "${GH_CONFIG_DIR:-}" != "poison" ] || exit 1\n'
        "echo 'gh version 2.99.0-fixture'\necho 'https://example.invalid'\n",
        encoding="utf8",
    )
    if os.name != "nt":
        shim.chmod(0o755)
    saved_cwd = os.getcwd()
    saved_env = {k: os.environ.get(k) for k in ("GH_TOKEN", "GH_CONFIG_DIR")}
    try:
        os.chdir(poison_cwd)
        os.environ["GH_TOKEN"] = "sentinel"
        os.environ["GH_CONFIG_DIR"] = "poison"
        require(
            gh_status(path=str(empty_bin))
            == "gh not installed (optional, for hosted PR workflows)",
            "cwd gh must not be resolved when absent from path",
        )
        require(
            gh_status(path=str(gh_bin) + os.pathsep + ".")
            == "gh version 2.99.0-fixture",
            "isolated single-line gh version",
        )
    finally:
        os.chdir(saved_cwd)
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    shim.write_text(
        "@echo off\r\n" if os.name == "nt" else "#!/usr/bin/env sh\nexit 0\n",
        encoding="utf8",
    )
    require(
        "WARN gh on PATH failed --version" in gh_status(path=str(gh_bin)),
        "blank gh output warning",
    )
    shim.write_text(
        "@echo off\r\necho gh version partial\r\necho fatal >&2\r\nexit /b 1\r\n"
        if os.name == "nt"
        else "#!/usr/bin/env sh\necho 'gh version partial'\necho 'fatal' >&2\nexit 1\n",
        encoding="utf8",
    )
    require(
        "WARN gh on PATH failed --version" in gh_status(path=str(gh_bin)),
        "broken gh warning",
    )
    repo = temp / "actions"
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    require(not list(warnings_for(repo)), "skip missing workflows")
    workflow = workflows / "ci.yaml"
    workflow.write_text(
        "  - uses: ./local\n  - uses: 'actions/checkout@v4'\n"
        "  - run: |\n      uses: example/tool@main\n"
    )
    warnings = list(warnings_for(repo))
    require(
        len(warnings) == 3
        and "dependabot-auto-merge" in warnings[0]
        and "dependabot.yml" in warnings[1]
        and "ci.yaml:2" in warnings[2],
        "missing auto-merge, dependabot coverage, and floating tag",
    )
    auto_merge = workflows / "dependabot-auto-merge.yml"
    auto_merge.write_text(
        (ROOT / ".github/workflows/dependabot-auto-merge.yml").read_text()
    )
    config = repo / ".github/dependabot.yml"
    standard = (ROOT / ".github/dependabot.yml").read_text()
    config.write_text(standard.replace("weekly", "monthly"))
    pin = "  - uses: example/tool@" + "a" * 40
    workflow.write_text(pin)
    warnings = list(warnings_for(repo))
    require(
        len(warnings) == 2 and "weekly" in warnings[0] and "comment" in warnings[1],
        "cadence and release comment",
    )
    config.write_text(standard.replace("    cooldown:\n      default-days: 7\n", ""))
    workflow.write_text(pin + " # v1.2.3\n")
    warnings = list(warnings_for(repo))
    require(
        len(warnings) == 1 and "cooldown" in warnings[0],
        "missing dependabot cooldown",
    )
    config.write_text(standard)
    require(not list(warnings_for(repo)), "compliant actions")
    workflow.write_text(
        "on:\n  pull_request_target:\njobs:\n  t:\n    steps:\n"
        "      - uses: actions/checkout@" + "a" * 40 + " # v7.0.1\n"
    )
    warnings = list(warnings_for(repo))
    require(
        len(warnings) == 1 and "actions/checkout" in warnings[0],
        "checkout inside pull_request_target",
    )
    workflow.write_text(
        "on:\n  push:\n    branches: [main]\njobs:\n  t:\n    steps:\n      - "
        + pin.strip()
        + " # v1.2.3\n"
    )
    warnings = list(warnings_for(repo))
    require(
        len(warnings) == 1 and "tags trigger" in warnings[0],
        "missing push tags trigger",
    )
    workflow.write_text(
        "on:\n  push:\n    branches: [main]\n    tags-ignore: ['tmp-*']\n"
    )
    warnings = list(warnings_for(repo))
    require(
        len(warnings) == 1 and "tags trigger" in warnings[0],
        "tags-ignore is not a tags trigger",
    )
    workflow.write_text("on:\n  push:\n    branches: [main]\n  tags:\n    - '*'\n")
    warnings = list(warnings_for(repo))
    require(len(warnings) == 1 and "tags trigger" in warnings[0], "tags outside push")
    workflow.write_text("on:\n  push: { branches: [main] }\n")
    warnings = list(warnings_for(repo))
    require(
        len(warnings) == 1 and "tags trigger" in warnings[0], "inline push without tags"
    )
    workflow.write_text("on:\n  push: { branches: [main], tags: ['v*'] }\n")
    require(not list(warnings_for(repo)), "inline push with tags")
    workflow.write_text(
        "on:\n  push:\n    branches: [main]\n    tags: ['*']\njobs:\n  t:\n    steps:\n      - "
        + pin.strip()
        + " # v1.2.3\n"
    )
    require(not list(warnings_for(repo)), "block push with tags")
    workflow.write_text("on:\n  workflow_dispatch:\n")
    require(not list(warnings_for(repo)), "workflow_dispatch needs no tags trigger")
    workflow.write_text(
        "on:\n  push:\n    branches: [main]\n    paths: ['.github/workflows/ci.yaml']\n"
    )
    require(not list(warnings_for(repo)), "path-scoped push needs no tags trigger")
    print("PASS offline Actions maintenance checks", flush=True)


def housekeeping_contract(root, project, target):
    remote = target.split("/", 1)[0]
    name = project.relative_to(root).as_posix()
    previous = git(project, "remote", "get-url", remote)
    git(project, "remote", "set-url", remote, str(project))
    git(project, "config", "status.showUntrackedFiles", "no")
    git(project, "branch", "fixture-updated", "HEAD")
    git(project, "update-ref", f"refs/remotes/{remote}/fixture-updated", "isolated")
    git(project, "update-ref", f"refs/remotes/{remote}/gone", "HEAD")
    manifest = project / "Cargo.toml"
    manifest.write_text("# synthetic")
    git(project, "add", "Cargo.toml")
    binary = project / "target/debug/example.exe"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"never run")
    os.utime(binary, (1000000000, 1000000000))
    gomod = project / "go.mod"
    gomod.write_text("module example\n")
    gocmd = project / "cmd/demo/main.go"
    gocmd.parent.mkdir(parents=True)
    gocmd.write_text("package main\n")
    git(project, "add", "go.mod", "cmd/demo/main.go")
    gobin = project / "bin/demo.exe"
    gobin.parent.mkdir(parents=True)
    gobin.write_bytes(b"never run")
    os.utime(gobin, (1000000000, 1000000000))
    goold = project / "bin/old-demo.exe"
    goold.write_bytes(b"never run")
    experiment = root / "scratch/P7-999"
    experiment.mkdir()
    before = snapshot(root)
    offline = json.loads(ws(root, "--json", "housekeeping"))["data"]
    row = offline["repositories"][name]
    require(
        not offline["online"] and row["comparison"] is None and offline["complete"],
        "housekeeping must default to offline",
    )
    require(
        row["ahead"]
        and row["behind"]
        and row["linked_worktrees"] == 1
        and row["staged"]
        and row["unstaged"]
        and row["untracked"],
        "Git inventory",
    )
    require(
        any(
            "target/debug/example.exe" in note and "predates" in note
            for note in row["findings"]
        ),
        "stale Cargo build",
    )
    require(
        any("bin/demo.exe" in note and "predates" in note for note in row["findings"]),
        "stale Go build",
    )
    require(
        any(
            "bin/old-demo.exe" in note and "obsolete" in note
            for note in row["findings"]
        ),
        "obsolete Go binary",
    )
    require(
        any("retention notes" in note for note in offline["findings"]),
        "scratch ownership",
    )
    require(
        any("P7-999-handoff" in note for note in offline["findings"])
        and offline["scratch_entries"],
        "handoff and scratch inventory",
    )
    live = json.loads(ws(root, "--json", "housekeeping", "--remote"))["data"]
    comparison = live["repositories"][name]["comparison"]
    require(
        "gone" in comparison["missing"] and "fixture-updated" in comparison["changed"],
        "remote comparison should report missing and changed heads",
    )
    require(before == snapshot(root), "housekeeping changed files or Git metadata")
    experiment.rmdir()
    git(project, "remote", "set-url", remote, previous)
    before = snapshot(root)
    failed = ws(root, "--json", "housekeeping", "--remote")
    require(
        not json.loads(failed)["data"]["complete"] and previous not in failed,
        "unavailable remote must be explicit and redacted",
    )
    require(before == snapshot(root), "failed check changed fixture")
    git(project, "update-ref", "-d", f"refs/remotes/{remote}/gone")
    git(project, "update-ref", "-d", f"refs/remotes/{remote}/fixture-updated")
    git(project, "branch", "-d", "fixture-updated")
    git(project, "config", "--unset", "status.showUntrackedFiles")
    git(project, "restore", "--staged", "Cargo.toml", "go.mod", "cmd/demo/main.go")
    manifest.unlink()
    gomod.unlink()
    gocmd.unlink()
    gocmd.parent.rmdir()
    gocmd.parent.parent.rmdir()
    gobin.unlink()
    goold.unlink()
    gobin.parent.rmdir()
    binary.unlink()
    binary.parent.rmdir()
    binary.parent.parent.rmdir()
    print("PASS read-only housekeeping, stale builds and remote comparison", flush=True)


def maintenance_contract(root, project, other, target):
    def doctor():
        return ws(root, "doctor")

    git(project, "branch", "--set-upstream-to", target)
    (other / "new file").write_bytes(b"shared")
    git(other, "add", "tracked", "new file")
    blob = git(other, "rev-parse", ":new file")
    git(other, "update-index", "--add", "--cacheinfo", f"120000,{blob},link")
    git(other, "update-index", "--force-remove", "retired")
    git(
        other,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "upstream change",
    )
    git(project, "update-ref", "refs/remotes/" + target, "isolated")
    git(
        project,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "--allow-empty",
        "-qm",
        "local",
    )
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
    housekeeping_contract(root, project, target)
    before = snapshot(root)
    output = doctor()
    names = sorted(p.parent.name for p in (root / ".agents/skills").glob("*/SKILL.md"))
    require(
        f"Workspace skills: {len(names)} (" in output and "on-demand bodies" in output,
        "workspace skill inventory",
    )
    require(before == snapshot(root), "doctor mutated fixture")
    extra = root / ".agents/skills/fixture-discovery/SKILL.md"
    extra.parent.mkdir()
    extra.write_text(
        "---\nname: fixture-discovery\ndescription: Temporary example\n---\nRead me."
    )
    validate(root)
    expect_invalid(root, extra, "bad", "skill fixture-discovery")
    for report in (
        doctor(),
        json.loads(ws(root, "--json", "doctor"))["data"]["output"],
    ):
        listed = next(
            line for line in report.splitlines() if line.startswith("Skills: ")
        )
        require(
            listed[8:].split(", ") == sorted(names + ["fixture-discovery"]),
            "skill discovery",
        )
    extra.unlink()
    extra.parent.rmdir()
    require(
        "'link' matches" not in output and "'retired' matches" not in output,
        "mistook symlink or ignored replacement for a duplicate",
    )
    for message in [
        "diverged",
        "'tracked' matches " + target,
        "'new file' matches " + target,
        "linked worktree isolated",
        "P7-999-handoff.md",
        "fixture.md overdue",
    ]:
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
    gh_dir = root.parent / "doctor-gh"
    gh_dir.mkdir()
    shim = gh_dir / ("gh.cmd" if os.name == "nt" else "gh")
    saved_path = ENV["PATH"]
    before_gh = snapshot(root)
    try:
        if os.name == "nt":
            no_gh_path = os.pathsep.join(
                p
                for p in saved_path.split(os.pathsep)
                if p.strip('"').strip()
                and not shutil.which(os.path.join(p.strip('"').strip(), "gh"))
            )
        else:
            no_gh = root.parent / "no-gh-bin"
            no_gh.mkdir()
            for tool in (
                "bash",
                "sh",
                "env",
                "git",
                "python3",
                "python",
                "dirname",
                "uname",
                "tr",
            ):
                src = shutil.which(tool, path=saved_path)
                if src:
                    (no_gh / tool).symlink_to(src)
            no_gh_path = str(no_gh)
        ENV["PATH"] = no_gh_path
        require(
            "gh not installed (optional, for hosted PR workflows)" in doctor(),
            "doctor missing gh output",
        )
        ENV["PATH"] = str(gh_dir) + os.pathsep + saved_path
        shim.write_text(
            "@echo off\r\necho gh version 2.99.0-fixture\r\necho https://example.invalid\r\n"
            if os.name == "nt"
            else "#!/usr/bin/env sh\necho 'gh version 2.99.0-fixture'\necho 'https://example.invalid'\n",
            encoding="utf8",
        )
        if os.name != "nt":
            shim.chmod(0o755)
        output = doctor()
        require(
            "gh version 2.99.0-fixture" in output
            and "https://example.invalid" not in output,
            "doctor gh version output",
        )
        shim.write_text(
            "@echo off\r\necho gh version partial\r\necho fatal >&2\r\nexit /b 1\r\n"
            if os.name == "nt"
            else "#!/usr/bin/env sh\necho 'gh version partial'\necho 'fatal' >&2\nexit 1\n",
            encoding="utf8",
        )
        report = json.loads(ws(root, "--json", "doctor"))
        require(
            report["ok"]
            and report["code"] == 0
            and "WARN gh on PATH failed --version" in report["data"]["output"]
            and "gh version partial" not in report["data"]["output"],
            "broken gh should not fail doctor",
        )
        require(before_gh == snapshot(root), "doctor gh checks mutated fixture")
    finally:
        ENV["PATH"] = saved_path
    print("PASS offline maintenance warnings and recovery", flush=True)


def suite(temp, level, files):
    # Keep all Git metadata, hooks, identity and indexes independent of the host.
    for key in list(ENV):
        if key.startswith("GIT_"):
            del ENV[key]
    ENV.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_OPTIONAL_LOCKS="0",
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="file",
    )
    source = temp / "source"
    source.mkdir()
    for rel in files:
        target = source / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    (source / "tasks").mkdir(parents=True, exist_ok=True)
    (source / "tasks/P8-999.md").write_text(
        "# P8-999 Remote operation\n\nStatus: complete\nEvidence: Verified in fixture.\n",
        encoding="utf8",
    )
    seed(source)
    root = temp / "clean workspace"
    git(temp, "clone", "-q", "--no-local", str(source), str(root))
    require(not (root / "repo").exists(), "unexpected local content")
    run(root, sys.executable, "-B", "scripts/bootstrap.py")
    validate(root)
    action_contract(temp)
    from workspace_day import command_contract, working_day

    command_contract(root, ENV, snapshot)
    run(root, sys.executable, "-B", "tests/integration/native_contract.py")
    run(root, sys.executable, "-B", "tests/integration/boundaries.py")
    run(root, sys.executable, "-B", "tests/integration/impact_contract.py")
    run(root, sys.executable, "-B", "tests/integration/project_bootstrap.py")
    run(root, sys.executable, "-B", "tests/integration/bootstrap_clone_contract.py")
    run(root, sys.executable, "-B", "tests/integration/closeout.py")
    run(root, sys.executable, "-B", "tests/integration/json_contract.py")
    run(root, sys.executable, "-B", "tests/integration/delegation_contract.py")
    run(root, sys.executable, "-B", "tests/integration/lifecycle_contract.py")
    run(root, sys.executable, "-B", "tests/integration/delivery_contract.py")
    run(root, sys.executable, "-B", "tests/integration/visibility_contract.py")
    run(root, sys.executable, "-B", "tests/integration/recovery_contract.py")
    run(root, sys.executable, "-B", "tests/integration/end_to_end_acceptance.py")
    run(root, sys.executable, "-B", "tests/integration/pr_brief_contract.py")
    run(root, sys.executable, "-B", "tests/integration/pool_routing_contract.py")
    from cli import caller_contract, launcher_contract

    launcher_contract(root, ENV)
    before = snapshot(root)
    run(root, sys.executable, "-B", "scripts/bootstrap.py")
    require(before == snapshot(root), "bootstrap changed existing state")
    print(
        "PASS clean clone, bootstrap twice, links, skills, registry and syntax",
        flush=True,
    )
    mandatory = root / ".agents/skills/research/SKILL.md"
    saved = mandatory.read_bytes()
    mandatory.unlink()
    try:
        validate(root)
    except SystemExit as error:
        require("skill research" in str(error), str(error))
    else:
        raise SystemExit("FAIL missing mandatory skill accepted")
    finally:
        mandatory.write_bytes(saved)
    adapter = root / "GEMINI.md"
    hidden = root / "adapter.disabled"
    adapter.rename(hidden)
    try:
        try:
            validate_instructions(root)
        except SystemExit as error:
            require(
                "invalid instruction import" in str(error),
                "wrong missing adapter error",
            )
        else:
            require(False, "missing adapter accepted")
    finally:
        hidden.rename(adapter)
    expect_invalid(
        root,
        root / "CLAUDE.md",
        "@AGENTS.md\nExtra rules",
        "invalid instruction import",
    )
    expect_invalid(
        root, root / "AGENTS.md", "[Preferences](missing.md)", "missing collaboration"
    )
    print("PASS client imports and preference discovery", flush=True)
    if level == "targeted":
        return

    def health(error=None):
        before = snapshot(root)
        run(root, sys.executable, "-B", "scripts/health_check.py", error=error)
        require(before == snapshot(root), "health mutated fixture")

    registry = root / "config/repos.yaml"
    original = registry.read_bytes()
    health("Missing standalone clone")
    registry.write_text("repositories:\n  - path: repo/../escape\n", encoding="utf8")
    health("Registry path")
    registry.write_bytes(original)
    projects = re.findall(
        r"  - path: (.+)\n    remote: (.+)\n    default_branch: (.+)",
        registry.read_text(encoding="utf8"),
    )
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
    for name in [
        ".env",
        ".env.dev",
        "credentials.json",
        "secrets.txt",
        "test.key",
        "private/note",
        "scratch/test",
        "config/local.yaml",
        "test.pem",
    ]:
        (root / name).write_text("synthetic")
    (root / ".env.example").write_text("public placeholder")
    before = snapshot(root)
    project_before = snapshot(project)
    run(root, sys.executable, "-B", "scripts/bootstrap.py")
    require(snapshot(root) == before, "bootstrap overwrote local data")
    health()
    git(root, "add", "-A")
    require(
        git(root, "diff", "--cached", "--name-only") == ".env.example", "unsafe staging"
    )
    require(
        json.loads(ws(root, "--json", "context"))["data"]["dirty"],
        "staged-only workspace change hidden",
    )
    require(snapshot(project) == project_before, "project changed")
    print(
        "PASS registry failure cases, read-only health, isolation and staging",
        flush=True,
    )
    maintenance_contract(root, project, other, f"{remote}/{branch}")
    from interoperability import task_contract, transfer

    task_contract(root, ENV, git, snapshot)
    if level != "acceptance":
        return
    transfer(temp, source, ENV, git, snapshot)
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
    expect_invalid(
        root, root / ".agents/skills/research/SKILL.md", "bad", "skill research"
    )
    expect_invalid(
        root,
        root / ".agents/skills/deliver/agents/openai.yaml",
        "interface:\n  allow_implicit_invocation: false\n",
        "Codex invocation deliver",
    )
    expect_invalid(
        root,
        root / ".claude/skills/deliver/SKILL.md",
        "disable-model-invocation: false",
        "Claude invocation deliver",
    )

    def event(action, error=None):
        result = run(
            root,
            sys.executable,
            "scripts/checkpoint.py",
            "P0-001",
            action,
            "fixture",
            error=error,
        )
        if not error:
            return json.loads(result)["stage"]

    require(event("start") == "working", "start")
    (root / "scratch/runs/P0-001/state.tmp").write_text("interrupted write")
    event("review", "Invalid transition")
    require(
        [event("fail") for _ in range(3)] == ["working", "working", "blocked"],
        "retry limit",
    )
    event("verify", "Invalid transition")
    require(event("status") == "blocked", "lost block")
    require(
        event("resume") == "working"
        and event("verify") == "verified"
        and event("review") == "awaiting-acceptance",
        "recovery",
    )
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
    require(
        not git(
            ROOT, "ls-files", "--", "repo", "worktrees", "scratch", "private", "local"
        ),
        "tracked local content",
    )
    require(
        not git(ROOT, "ls-files", "-ci", "--exclude-standard"), "tracked ignored files"
    )
    print("PASS Git preflight", flush=True)
    if level == "preflight":
        run(ROOT, sys.executable, "-B", "scripts/health_check.py")
        print("PASS live health")
        sys.exit()
    files = []
    # A local rename can leave the old, absent path in the index until staging.
    deleted = set(git(ROOT, "ls-files", "-z", "--deleted").split("\0"))
    for name in git(
        ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard"
    ).split("\0"):
        if not name or name in deleted:
            continue
        p = Path(name)
        if (
            not p.match(".claude/skills/*/SKILL.md")
            and p.parts[0]
            not in [
                ".agents",
                ".github",
                ".opencode",
                "config",
                "scripts",
                "docs",
                "planning",
                "workflows",
                "templates",
                "tests",
                "knowledge",
                "automations",
                "tasks",
                "research",
            ]
            and name
            not in (
                ".gitignore",
                ".gitattributes",
                "LICENSE",
                "debt.json",
                "README.md",
                "AGENTS.md",
                "GEMINI.md",
                "CLAUDE.md",
            )
        ):
            continue
        require(
            (ROOT / p).resolve().is_relative_to(ROOT) and not (ROOT / p).is_symlink(),
            "unsafe file",
        )
        files.append(p)
    with tempfile.TemporaryDirectory(prefix="workspace-test-") as tmp:
        suite(Path(tmp), level, files)
