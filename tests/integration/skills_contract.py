"""Regression tests for tool-agnostic skill registration, adapters and commands."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from workspace_day import check, invoke


def _clone_workspace(src: Path, dst: Path) -> None:
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "repo", "scratch", "worktrees", "private"
        ),
    )


def _fresh_home_env(env: dict[str, str], empty_home: Path) -> dict[str, str]:
    clean = dict(env)
    clean["HOME"] = str(empty_home)
    clean["USERPROFILE"] = str(empty_home)
    clean["XDG_CONFIG_HOME"] = str(empty_home / ".config")
    return clean


def skills_contract(root: Path, env: dict[str, str]) -> None:
    # 1. Fresh-clone behavior without any personal ~/.config/opencode/ files.
    with tempfile.TemporaryDirectory(prefix="ws-empty-home-") as tmp_home:
        fresh_env = _fresh_home_env(env, Path(tmp_home))
        listed = json.loads(invoke(root, fresh_env, "--json", "skills"))["data"][
            "skills"
        ]
        ids = {row["id"] for row in listed}
        check(
            {"autopsy", "diagnose", "critique", "code-review", "research", "deliver"}
            <= ids,
            "ws skills list missing expected skills",
        )
        autopsy_row = next(row for row in listed if row["id"] == "autopsy")
        check(
            autopsy_row["invocation"] == "explicit"
            and autopsy_row["execution"] == "current"
            and autopsy_row["commands"] == ["autopsy"]
            and all(autopsy_row["adapters"].values()),
            "autopsy registration contract",
        )
        checked = json.loads(invoke(root, fresh_env, "--json", "skills", "check"))[
            "data"
        ]
        check(
            checked["skills"] >= 12 and checked["commands"] >= 13,
            "ws skills check counts",
        )

    # 2. Mutated disposable workspace copies for negative controls & scaffolding.
    with tempfile.TemporaryDirectory(prefix="ws-skills-neg-") as tmp_dir:
        tmp = Path(tmp_dir)

        # (a) Missing registration for a new skill directory.
        case_a = tmp / "missing-reg"
        _clone_workspace(root, case_a)
        extra = case_a / ".agents/skills/unregistered-skill/SKILL.md"
        extra.parent.mkdir(parents=True)
        extra.write_text(
            "---\nname: unregistered-skill\ndescription: Unregistered skill\n---\n\nBody.\n",
            encoding="utf8",
        )
        out = invoke(case_a, env, "skills", "check", code=1)
        check("Unregistered skill" in out, "expected unregistered skill failure")

        # (b) Provider-specific role name in registry & command.
        case_b = tmp / "provider-role"
        _clone_workspace(root, case_b)
        reg_path = case_b / "config/skills.json"
        reg = json.loads(reg_path.read_text(encoding="utf8"))
        reg["commands"]["creview"]["role"] = "claude-reviewer"
        reg_path.write_text(json.dumps(reg, indent=2) + "\n", encoding="utf8")
        out = invoke(case_b, env, "skills", "check", code=1)
        check("provider-specific role" in out, "expected provider role failure")

        # (c) Mismatched agent assignment between registry and command file.
        case_c = tmp / "mismatched-agent"
        _clone_workspace(root, case_c)
        diag_cmd = case_c / ".opencode/commands/diagnose.md"
        diag_cmd.write_text(
            diag_cmd.read_text(encoding="utf8").replace(
                "agent: specialist", "agent: reviewer"
            ),
            encoding="utf8",
        )
        out = invoke(case_c, env, "skills", "check", code=1)
        check(
            "agent must match registered role" in out, "expected agent mismatch failure"
        )

        # (d) Missing $ARGUMENTS, hardcoded model, fragile relative link, wrong execution mode.
        case_d = tmp / "bad-command"
        _clone_workspace(root, case_d)
        autopsy_cmd = case_d / ".opencode/commands/autopsy.md"
        autopsy_cmd.write_text(
            "---\ndescription: Bad\nmodel: openai/gpt-6.3-astra\nsubagent: true\n---\n\n"
            "See ../../.agents/skills/autopsy/SKILL.md\n",
            encoding="utf8",
        )
        out = invoke(case_d, env, "skills", "check", code=1)
        check(
            "must not hardcode model" in out
            and "must not set subagent" in out
            and "missing $ARGUMENTS" in out
            and "fragile command-relative" in out,
            "expected bad command contract failures",
        )

        # (e) Missing OpenCode explicit adapter / wrong autoinvoke value.
        case_e = tmp / "bad-opencode-adapter"
        _clone_workspace(root, case_e)
        oc_adapter = case_e / ".opencode/skills/autopsy/SKILL.md"
        oc_adapter.write_text(
            oc_adapter.read_text(encoding="utf8").replace(
                "opencode/autoinvoke: false", "opencode/autoinvoke: true"
            ),
            encoding="utf8",
        )
        out = invoke(case_e, env, "skills", "check", code=1)
        check("OpenCode invocation autopsy" in out, "expected OpenCode adapter failure")

        # (f) Automatic skill given an explicit-only adapter fails.
        case_f = tmp / "auto-with-adapter"
        _clone_workspace(root, case_f)
        bad_auto = case_f / ".opencode/skills/research/SKILL.md"
        bad_auto.parent.mkdir(parents=True)
        bad_auto.write_text("---\nname: research\n---\n", encoding="utf8")
        out = invoke(case_f, env, "skills", "check", code=1)
        check(
            "must not define an explicit-only OpenCode adapter" in out,
            "expected automatic skill adapter rejection",
        )

        # (g) Scaffolding via `ws skills new` creates all adapters & refuses overwrite.
        case_g = tmp / "scaffold"
        _clone_workspace(root, case_g)
        created = json.loads(
            invoke(
                case_g,
                env,
                "--json",
                "skills",
                "new",
                "triage-check",
                "--explicit",
                "--read-only",
                "--background",
                "--role",
                "specialist",
                "--description",
                "Run a focused read-only triage check",
            )
        )["data"]
        check(created["skill"] == "triage-check", "scaffold skill name")
        check(
            (case_g / ".agents/skills/triage-check/SKILL.md").is_file()
            and (case_g / ".agents/skills/triage-check/agents/openai.yaml").is_file()
            and (case_g / ".claude/skills/triage-check/SKILL.md").is_file()
            and (case_g / ".opencode/skills/triage-check/SKILL.md").is_file()
            and (case_g / ".opencode/commands/triage-check.md").is_file(),
            "scaffold created all adapters",
        )
        # Update DEC-003 in disposable copy so full `ws skills check` succeeds.
        dec003 = case_g / "knowledge/decisions/DEC-003-skill-invocation.md"
        dec003.write_text(
            dec003.read_text(encoding="utf8").replace(
                "simplify and workspace-audit.",
                "simplify, triage-check and workspace-audit.",
            ),
            encoding="utf8",
        )
        invoke(case_g, env, "skills", "check")
        # Refuses to overwrite existing skill.
        dup_out = invoke(
            case_g,
            env,
            "skills",
            "new",
            "triage-check",
            "--description",
            "Duplicate attempt",
            code=1,
        )
        check("already registered" in dup_out, "expected duplicate refusal")
        # Refuses provider-specific role during scaffolding.
        prov_out = invoke(
            case_g,
            env,
            "skills",
            "new",
            "bad-role-skill",
            "--background",
            "--role",
            "claude-specialist",
            "--description",
            "Should reject provider role",
            code=1,
        )
        check(
            "provider-neutral" in prov_out, "expected provider role refusal on scaffold"
        )

    print("PASS tool-agnostic skill registration, adapters and commands")
