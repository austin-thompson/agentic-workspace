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
        # Unfinished TODO scaffold placeholder is rejected until replaced.
        todo_out = invoke(case_g, env, "skills", "check", code=1)
        check(
            "unfinished TODO scaffold placeholder" in todo_out,
            "expected unfinished TODO scaffold rejection",
        )
        triage_skill = case_g / ".agents/skills/triage-check/SKILL.md"
        triage_skill.write_text(
            "---\nname: triage-check\ndescription: Run a focused read-only triage check\n---\n\n"
            "Inspect the reported symptoms and return root cause evidence.\n",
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

        # (h) Registry disagreement: skill vs command role/execution & null registration.
        case_h = tmp / "registry-disagree"
        _clone_workspace(root, case_h)
        reg_h_path = case_h / "config/skills.json"
        reg_h = json.loads(reg_h_path.read_text(encoding="utf8"))
        reg_h["skills"]["diagnose"]["role"] = "reviewer"
        reg_h["skills"]["autopsy"]["execution"] = "background"
        reg_h["skills"]["research"] = None
        reg_h_path.write_text(json.dumps(reg_h, indent=2) + "\n", encoding="utf8")
        out_h = invoke(case_h, env, "skills", "check", code=1)
        check(
            "disagrees with skill diagnose role" in out_h
            and "disagrees with skill autopsy execution" in out_h
            and "Skill research registration must be an object" in out_h,
            f"expected registry disagreement failures, got: {out_h}",
        )

        # (i) Shell execution block, duplicate $ARGUMENTS, duplicate/unsupported FM keys, personal path.
        case_i = tmp / "command-hardening"
        _clone_workspace(root, case_i)
        autopsy_i = case_i / ".opencode/commands/autopsy.md"
        autopsy_i.write_text(
            "---\ndescription: One\ndescription: Two\nextra: bad\n---\n\n"
            "Load the `autopsy` skill using the `skill` tool (`.agents/skills/autopsy/SKILL.md`).\n"
            "See C:/Users/alice/notes.md\n"
            "!`git status`\n"
            "$ARGUMENTS\n$ARGUMENTS\n",
            encoding="utf8",
        )
        out_i = invoke(case_i, env, "skills", "check", code=1)
        check(
            "duplicate frontmatter key: description" in out_i
            and "unsupported frontmatter key: extra" in out_i
            and "duplicate $ARGUMENTS" in out_i
            and "shell execution blocks" in out_i
            and "personal absolute path" in out_i,
            f"expected hardened command failures, got: {out_i}",
        )

        # (j) Duplicate JSON key and unknown key in config/skills.json.
        case_j = tmp / "dup-json"
        _clone_workspace(root, case_j)
        raw_j = (case_j / "config/skills.json").read_text(encoding="utf8")
        (case_j / "config/skills.json").write_text(
            raw_j.replace('"schema": 1,', '"schema": 1, "schema": 1,', 1),
            encoding="utf8",
        )
        out_j = invoke(case_j, env, "skills", "check", code=1)
        check(
            "Duplicate JSON key" in out_j, f"expected duplicate JSON key error: {out_j}"
        )

        # (k) Rollback safety on interrupted scaffold_skill write.
        import sys
        from unittest import mock

        sys.path.insert(0, str(root / "scripts"))
        import skills as skills_mod

        case_k = tmp / "scaffold-rollback"
        _clone_workspace(root, case_k)
        with mock.patch.object(
            skills_mod, "atomic_write_json", side_effect=OSError("simulated write fail")
        ):
            try:
                skills_mod.scaffold_skill(
                    case_k,
                    "interrupted-skill",
                    description="Test interrupted scaffold rollback",
                    invocation="explicit",
                )
            except OSError:
                pass
            else:
                raise AssertionError("expected OSError from simulated write failure")
        check(
            not (case_k / ".agents/skills/interrupted-skill").exists()
            and not (case_k / ".claude/skills/interrupted-skill").exists()
            and not (case_k / ".opencode/skills/interrupted-skill").exists()
            and not (case_k / ".opencode/commands/interrupted-skill.md").exists(),
            "interrupted scaffold left partial files behind",
        )
        invoke(case_k, env, "skills", "check")

    print("PASS tool-agnostic skill registration, adapters and commands")
