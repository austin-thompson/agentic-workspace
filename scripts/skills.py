"""Tool-agnostic workspace skill registry, adapter validation and scaffolding."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from ws_io import atomic_write_json

REGISTRY_PATH = Path("config/skills.json")
SKILL_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VALID_INVOCATIONS = frozenset({"automatic", "explicit"})
VALID_ACCESS = frozenset({"read-only", "read-write"})
VALID_EXECUTIONS = frozenset({"current", "background"})
REGISTRY_TOP_KEYS = frozenset({"schema", "skills", "commands"})
SKILL_META_KEYS = frozenset({"invocation", "access", "execution", "role"})
COMMAND_META_KEYS = frozenset({"skill", "execution", "role"})
COMMAND_FM_KEYS = frozenset({"description", "agent", "subagent"})
SHELL_BLOCK_RE = re.compile(r"!`[^`\n]+`|^\s*!`", re.MULTILINE)
PERSONAL_PATH_RE = re.compile(
    r"(?:[A-Za-z]:[/\\]Users[/\\][^/\\\s<>`\"']+)"
    r"|(?:(?<![A-Za-z0-9_])/(?:Users|home)/[^/\s<>`\"']+)"
)
SCAFFOLD_TODO_RE = re.compile(r"(?m)^\s*TODO:\s")
PROVIDER_TOKENS = (
    "claude",
    "anthropic",
    "openai",
    "chatgpt",
    "gpt",
    "gemini",
    "google",
    "opus",
    "sonnet",
    "haiku",
    "deepseek",
    "codex",
)


def _has_provider_token(value: str) -> bool:
    tokens = set(re.split(r"[^a-z0-9]+", value.lower()))
    return any(token in tokens for token in PROVIDER_TOKENS)


def _has_personal_path(text: str) -> str | None:
    for match in PERSONAL_PATH_RE.finditer(text):
        found = match.group(0)
        if "<" in found or "$" in found or "%" in found:
            continue
        return found
    return None


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key in {REGISTRY_PATH.as_posix()}: {key}")
        obj[key] = value
    return obj


def load_registry(root: Path) -> dict[str, Any]:
    path = root / REGISTRY_PATH
    if not path.is_file():
        raise ValueError(f"Missing skill registry: {REGISTRY_PATH.as_posix()}")
    try:
        data = json.loads(
            path.read_text(encoding="utf8"),
            object_pairs_hook=_reject_duplicate_json_keys,
        )
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {REGISTRY_PATH.as_posix()}: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError("Skill registry must be a JSON object with schema: 1")
    extra_top = sorted(set(data) - REGISTRY_TOP_KEYS)
    if extra_top:
        raise ValueError(
            f"Unknown top-level key(s) in {REGISTRY_PATH.as_posix()}: {', '.join(extra_top)}"
        )
    skills = data.get("skills")
    commands = data.get("commands")
    if not (isinstance(skills, dict) and isinstance(commands, dict)) or not skills:
        raise ValueError(
            "Skill registry requires non-empty 'skills' and 'commands' objects"
        )
    return data


def _parse_frontmatter(text: str) -> tuple[str, str] | None:
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return None
    parts = normalized.split("---\n", 2)
    if len(parts) != 3 or parts[0] != "":
        return None
    return parts[1], parts[2]


def _parse_command_frontmatter(
    cmd_name: str, fm: str
) -> tuple[dict[str, str], list[str]]:
    fields: dict[str, str] = {}
    errors: list[str] = []
    for raw_line in fm.splitlines():
        if not raw_line.strip():
            continue
        match = re.match(r"^([a-zA-Z0-9_-]+):\s*(.*?)\s*$", raw_line)
        if not match:
            errors.append(
                f"Command {cmd_name} has malformed frontmatter line: {raw_line!r}"
            )
            continue
        key, value = match.group(1), match.group(2)
        if key in fields:
            errors.append(f"Command {cmd_name} has duplicate frontmatter key: {key}")
            continue
        if key == "model":
            errors.append(f"Command {cmd_name} must not hardcode model in workspace")
            fields[key] = value
            continue
        if key not in COMMAND_FM_KEYS:
            errors.append(f"Command {cmd_name} has unsupported frontmatter key: {key}")
            continue
        fields[key] = value
    return fields, errors


def _extract_canonical(
    path: Path, expected_name: str
) -> tuple[str | None, str, list[str]]:
    errors: list[str] = []
    if not path.is_file():
        return None, "", [f"Missing canonical skill: {path.as_posix()}"]
    text = path.read_text(encoding="utf8").replace("\r\n", "\n")
    match = re.fullmatch(
        rf"---\nname: {re.escape(expected_name)}\ndescription: ([^\n:#+]+?)\n---\n(\s*\S[\s\S]*)",
        text,
    )
    if not match:
        errors.append(
            f"Canonical skill {expected_name} must use minimal tool-agnostic frontmatter (name + description only) and non-empty body"
        )
        return None, "", errors
    return match.group(1).strip(), match.group(2), errors


def _codex_explicit(root: Path, name: str) -> bool:
    path = root / ".agents/skills" / name / "agents/openai.yaml"
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf8").replace("\r\n", "\n")
    return "policy:\n  allow_implicit_invocation: false\n" in ("\n" + text + "\n")


def _claude_adapter_ok(root: Path, name: str, description: str) -> bool:
    path = root / ".claude/skills" / name / "SKILL.md"
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf8").replace("\r\n", "\n")
    expected_prefix = (
        f"---\nname: {name}\ndescription: {description}\n"
        "disable-model-invocation: true\n---\n"
    )
    return text.startswith(expected_prefix) and (
        f"../../../.agents/skills/{name}/SKILL.md" in text
    )


def _opencode_adapter_ok(root: Path, name: str, description: str) -> bool:
    path = root / ".opencode/skills" / name / "SKILL.md"
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf8").replace("\r\n", "\n")
    expected_prefix = (
        f"---\nname: {name}\ndescription: {description}\n"
        "metadata:\n  opencode/autoinvoke: false\n---\n"
    )
    return (
        text.startswith(expected_prefix)
        and f".agents/skills/{name}/SKILL.md" in text
        and f"../../../.agents/skills/{name}/SKILL.md" in text
    )


def required_skill_paths(root: Path) -> list[str]:
    registry = load_registry(root)
    paths = [REGISTRY_PATH.as_posix()]
    for name in sorted(registry["skills"]):
        paths.append(f".agents/skills/{name}/SKILL.md")
    return paths


def list_skills(root: Path) -> list[dict[str, Any]]:
    registry = load_registry(root)
    skills = registry["skills"]
    commands = registry["commands"]
    cmds_by_skill: dict[str, list[str]] = {name: [] for name in skills}
    for cmd_name, meta in sorted(commands.items()):
        if isinstance(meta, dict):
            skill_id = meta.get("skill")
            if skill_id in cmds_by_skill:
                cmds_by_skill[skill_id].append(cmd_name)

    rows: list[dict[str, Any]] = []
    for name in sorted(skills):
        meta = skills[name] if isinstance(skills[name], dict) else {}
        canonical = root / ".agents/skills" / name / "SKILL.md"
        desc, _, _ = _extract_canonical(canonical, name)
        rows.append(
            {
                "id": name,
                "invocation": meta.get("invocation"),
                "access": meta.get("access"),
                "execution": meta.get("execution"),
                "role": meta.get("role"),
                "description": desc or "",
                "commands": cmds_by_skill[name],
                "adapters": {
                    "canonical": canonical.is_file(),
                    "codex": _codex_explicit(root, name),
                    "claude": (root / ".claude/skills" / name / "SKILL.md").is_file(),
                    "opencode": (
                        root / ".opencode/skills" / name / "SKILL.md"
                    ).is_file(),
                },
            }
        )
    return rows


def validate_skills(root: Path, *, check_dec003: bool = True) -> list[str]:
    errors: list[str] = []
    try:
        registry = load_registry(root)
    except ValueError as exc:
        return [str(exc)]

    skills: dict[str, Any] = registry["skills"]
    commands: dict[str, Any] = registry["commands"]

    discovered = {p.parent.name for p in (root / ".agents/skills").glob("*/SKILL.md")}
    registered = set(skills)
    for missing in sorted(discovered - registered):
        errors.append(f"Unregistered skill in .agents/skills/: {missing}")
    for missing in sorted(registered - discovered):
        errors.append(f"Missing canonical skill {missing}")

    explicit_skills: set[str] = set()
    automatic_skills: set[str] = set()

    for name in sorted(registered | discovered):
        if not SKILL_ID_RE.fullmatch(name):
            errors.append(f"Invalid skill ID (must be lowercase kebab-case): {name}")
            continue
        if name not in skills:
            continue
        meta = skills.get(name)
        if not isinstance(meta, dict):
            errors.append(f"Skill {name} registration must be an object")
            continue
        extra_keys = sorted(set(meta) - SKILL_META_KEYS)
        if extra_keys:
            errors.append(
                f"Skill {name} has unknown registry key(s): {', '.join(extra_keys)}"
            )
        invocation = meta.get("invocation")
        access = meta.get("access")
        execution = meta.get("execution")
        role = meta.get("role")
        if invocation not in VALID_INVOCATIONS:
            errors.append(f"Skill {name} has invalid invocation: {invocation!r}")
        if access not in VALID_ACCESS:
            errors.append(f"Skill {name} has invalid access: {access!r}")
        if execution not in VALID_EXECUTIONS:
            errors.append(f"Skill {name} has invalid execution: {execution!r}")
        if execution == "current" and role is not None:
            errors.append(f"Current-session skill {name} must not declare a role")
        elif role is not None:
            if not isinstance(role, str) or not SKILL_ID_RE.fullmatch(role):
                errors.append(f"Skill {name} has invalid role: {role!r}")
            elif _has_provider_token(role):
                errors.append(f"Skill {name} uses provider-specific role name: {role}")

        canonical = root / ".agents/skills" / name / "SKILL.md"
        desc, canonical_body, canonical_errors = _extract_canonical(canonical, name)
        errors.extend(canonical_errors)
        if desc is None:
            continue
        if SCAFFOLD_TODO_RE.search(canonical_body):
            errors.append(
                f"Canonical skill {name} still contains unfinished TODO scaffold placeholder"
            )
        personal_hit = _has_personal_path(canonical_body)
        if personal_hit:
            errors.append(
                f"Canonical skill {name} contains personal absolute path: {personal_hit}"
            )

        codex_flag = _codex_explicit(root, name)
        claude_path = root / ".claude/skills" / name / "SKILL.md"
        opencode_path = root / ".opencode/skills" / name / "SKILL.md"

        if invocation == "explicit":
            explicit_skills.add(name)
            if not codex_flag:
                errors.append(f"Codex invocation {name}: missing opt-in policy")
            if not _claude_adapter_ok(root, name, desc):
                errors.append(
                    f"Claude invocation {name}: missing or mismatched adapter"
                )
            if not _opencode_adapter_ok(root, name, desc):
                errors.append(
                    f"OpenCode invocation {name}: missing or mismatched adapter (.opencode/skills/{name}/SKILL.md)"
                )
            if name not in commands:
                errors.append(
                    f"Explicit skill {name} missing matching OpenCode command in registry"
                )
        elif invocation == "automatic":
            automatic_skills.add(name)
            if codex_flag:
                errors.append(
                    f"Automatic skill {name} must not disable Codex implicit invocation"
                )
            if claude_path.exists():
                errors.append(
                    f"Automatic skill {name} must not define an explicit-only Claude adapter"
                )
            if opencode_path.exists():
                errors.append(
                    f"Automatic skill {name} must not define an explicit-only OpenCode adapter"
                )

    # Check for orphan adapters under .claude/skills and .opencode/skills.
    for client_dir in (".claude/skills", ".opencode/skills"):
        for path in sorted((root / client_dir).glob("*/SKILL.md")):
            if path.parent.name not in explicit_skills:
                errors.append(
                    f"Unexpected adapter {client_dir}/{path.parent.name}/SKILL.md for non-explicit skill"
                )

    # Validate OpenCode commands.
    cmd_dir = root / ".opencode/commands"
    discovered_cmds = (
        {p.stem: p for p in cmd_dir.glob("*.md")} if cmd_dir.is_dir() else {}
    )
    registered_cmds = set(commands)
    for orphan in sorted(set(discovered_cmds) - registered_cmds):
        errors.append(f"Unregistered OpenCode command: .opencode/commands/{orphan}.md")
    for missing in sorted(registered_cmds - set(discovered_cmds)):
        errors.append(f"Registered OpenCode command missing file: {missing}.md")

    for cmd_name in sorted(registered_cmds & set(discovered_cmds)):
        meta = commands[cmd_name]
        if not isinstance(meta, dict):
            errors.append(f"Command {cmd_name} registration must be an object")
            continue
        extra_cmd_keys = sorted(set(meta) - COMMAND_META_KEYS)
        if extra_cmd_keys:
            errors.append(
                f"Command {cmd_name} has unknown registry key(s): {', '.join(extra_cmd_keys)}"
            )
        skill_id = meta.get("skill")
        execution = meta.get("execution")
        role = meta.get("role")
        skill_meta = skills.get(skill_id) if isinstance(skill_id, str) else None
        if skill_id not in skills or not isinstance(skill_meta, dict):
            errors.append(f"Command {cmd_name} references unknown skill: {skill_id!r}")
        if execution not in VALID_EXECUTIONS:
            errors.append(f"Command {cmd_name} has invalid execution: {execution!r}")
        if isinstance(skill_meta, dict):
            skill_exec = skill_meta.get("execution")
            skill_role = skill_meta.get("role")
            if (
                execution in VALID_EXECUTIONS
                and skill_exec in VALID_EXECUTIONS
                and execution != skill_exec
            ):
                errors.append(
                    f"Command {cmd_name} execution ({execution}) disagrees with skill {skill_id} execution ({skill_exec})"
                )
            if skill_role is not None and role != skill_role:
                errors.append(
                    f"Command {cmd_name} role ({role!r}) disagrees with skill {skill_id} role ({skill_role!r})"
                )
        if execution == "background":
            if not isinstance(role, str) or not SKILL_ID_RE.fullmatch(role):
                errors.append(
                    f"Background command {cmd_name} requires a valid provider-neutral role"
                )
            elif _has_provider_token(role):
                errors.append(
                    f"Command {cmd_name} uses provider-specific role name: {role}"
                )
        elif role is not None:
            errors.append(f"Current-session command {cmd_name} must not declare a role")

        text = discovered_cmds[cmd_name].read_text(encoding="utf8")
        parsed = _parse_frontmatter(text)
        if parsed is None:
            errors.append(f"Command {cmd_name} missing valid YAML frontmatter")
            continue
        fm, body = parsed
        fm_fields, fm_errors = _parse_command_frontmatter(cmd_name, fm)
        errors.extend(fm_errors)
        if not fm_fields.get("description"):
            errors.append(f"Command {cmd_name} missing frontmatter description")

        agent_val = fm_fields.get("agent")
        subagent_val = fm_fields.get("subagent")

        if execution == "background":
            if not agent_val or agent_val != role:
                errors.append(
                    f"Background command {cmd_name} agent must match registered role {role!r}"
                )
            if subagent_val != "true":
                errors.append(f"Background command {cmd_name} must set subagent: true")
        elif execution == "current":
            if agent_val is not None:
                errors.append(f"Current-session command {cmd_name} must not set agent:")
            if subagent_val is not None:
                errors.append(
                    f"Current-session command {cmd_name} must not set subagent:"
                )

        if not body.strip():
            errors.append(f"Command {cmd_name} body is empty")
        arg_count = body.count("$ARGUMENTS")
        if arg_count == 0:
            errors.append(f"Command {cmd_name} missing $ARGUMENTS forwarding")
        elif arg_count > 1:
            errors.append(
                f"Command {cmd_name} has duplicate $ARGUMENTS forwarding ({arg_count} occurrences)"
            )
        if SHELL_BLOCK_RE.search(body):
            errors.append(
                f"Command {cmd_name} must not embed shell execution blocks (!`...`)"
            )
        personal_cmd_hit = _has_personal_path(body)
        if personal_cmd_hit:
            errors.append(
                f"Command {cmd_name} contains personal absolute path: {personal_cmd_hit}"
            )
        if "../../.agents/skills/" in body or "../../workflows/" in body:
            errors.append(
                f"Command {cmd_name} must not use fragile command-relative ../../ links"
            )
        if isinstance(skill_id, str) and skill_id in skills:
            expected_path = f".agents/skills/{skill_id}/SKILL.md"
            canonical_target = root / expected_path
            if (
                f"`{skill_id}`" not in body
                or expected_path not in body
                or not (
                    "`skill` tool" in body
                    or f"Load the `{skill_id}` skill" in body
                    or f"Read `{expected_path}`" in body
                )
            ):
                errors.append(
                    f"Command {cmd_name} must explicitly invoke `{skill_id}` via the `skill` tool and reference {expected_path}"
                )
            if (
                not canonical_target.is_file()
                or not canonical_target.resolve().is_relative_to(root.resolve())
            ):
                errors.append(
                    f"Command {cmd_name} canonical skill path does not resolve inside workspace: {expected_path}"
                )

    if check_dec003:
        dec003_path = root / "knowledge/decisions/DEC-003-skill-invocation.md"
        if not dec003_path.is_file():
            errors.append("Missing knowledge/decisions/DEC-003-skill-invocation.md")
        else:
            dec003 = dec003_path.read_text(encoding="utf8")
            if "config/skills.json" not in dec003:
                errors.append(
                    "DEC-003 must reference config/skills.json as the canonical skill inventory"
                )

    return errors


def skill_inventory_summary(root: Path) -> str:
    skills = sorted((root / ".agents/skills").glob("*/SKILL.md"))
    descriptions = bodies = codex_explicit = claude_explicit = opencode_explicit = 0
    for path in skills:
        text = path.read_text(encoding="utf8").replace("\r\n", "\n")
        header, _, body = text.partition("\n---\n")
        descriptions += sum(
            len(line.removeprefix("description: "))
            for line in header.splitlines()
            if line.startswith("description: ")
        )
        bodies += len(body.strip())
        name = path.parent.name
        if _codex_explicit(root, name):
            codex_explicit += 1
        if (root / ".claude/skills" / name / "SKILL.md").is_file():
            claude_explicit += 1
        if (root / ".opencode/skills" / name / "SKILL.md").is_file():
            opencode_explicit += 1
    startup = sum(
        len((root / name).read_text(encoding="utf8"))
        for name in ("AGENTS.md", "knowledge/preferences/PREF-001-collaboration.md")
    )
    return (
        f"Workspace skills: {len(skills)} "
        f"(explicit: Codex {codex_explicit}, Claude {claude_explicit}, OpenCode {opencode_explicit}). "
        f"Characters: descriptions {descriptions}, on-demand bodies {bodies}, "
        f"AGENTS.md + preferences {startup}\n"
        "Skills: " + ", ".join(path.parent.name for path in skills)
    )


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
    try:
        with tmp.open("w", encoding="utf8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def scaffold_skill(
    root: Path,
    name: str,
    *,
    description: str,
    invocation: str = "explicit",
    access: str = "read-only",
    execution: str = "current",
    role: str | None = None,
) -> dict[str, Any]:
    if not SKILL_ID_RE.fullmatch(name):
        raise ValueError(f"Invalid skill name (use lowercase kebab-case): {name}")
    desc = description.strip()
    if not desc or any(ch in desc for ch in ("\n", "\r", ":", "#", "+")):
        raise ValueError(
            "Description must be a single non-empty line without ':', '#', or '+'"
        )
    if invocation not in VALID_INVOCATIONS:
        raise ValueError(f"Invalid invocation: {invocation}")
    if access not in VALID_ACCESS:
        raise ValueError(f"Invalid access: {access}")
    if execution not in VALID_EXECUTIONS:
        raise ValueError(f"Invalid execution: {execution}")
    if execution == "background":
        if not role or not SKILL_ID_RE.fullmatch(role) or _has_provider_token(role):
            raise ValueError(
                "Background skills require a provider-neutral kebab-case --role"
            )
    elif role is not None:
        raise ValueError("--role is only valid with --background")

    registry = load_registry(root)
    if name in registry["skills"]:
        raise ValueError(f"Skill already registered: {name}")

    canonical = root / ".agents/skills" / name / "SKILL.md"
    codex_file = root / ".agents/skills" / name / "agents/openai.yaml"
    claude_file = root / ".claude/skills" / name / "SKILL.md"
    opencode_skill_file = root / ".opencode/skills" / name / "SKILL.md"
    opencode_cmd_file = root / ".opencode/commands" / f"{name}.md"

    access_note = "read-only " if access == "read-only" else ""
    canonical_body = (
        f"---\nname: {name}\ndescription: {desc}\n---\n\n"
        f"TODO: Document purpose, inputs, {access_note}steps, and expected output for `{name}`.\n"
    )
    planned: list[tuple[Path, str]] = [(canonical, canonical_body)]

    if invocation == "explicit":
        claude_body = (
            f"---\nname: {name}\ndescription: {desc}\ndisable-model-invocation: true\n---\n\n"
            f"Read and follow the [workspace skill](../../../.agents/skills/{name}/SKILL.md) for this request.\n"
        )
        opencode_body = (
            f"---\nname: {name}\ndescription: {desc}\nmetadata:\n  opencode/autoinvoke: false\n---\n\n"
            f"Read and follow `.agents/skills/{name}/SKILL.md` ([canonical skill](../../../.agents/skills/{name}/SKILL.md)) for this request.\n"
        )
        planned.append((codex_file, "policy:\n  allow_implicit_invocation: false\n"))
        planned.append((claude_file, claude_body))
        planned.append((opencode_skill_file, opencode_body))
        if execution == "background":
            cmd_content = (
                f"---\ndescription: {desc}\nagent: {role}\nsubagent: true\n---\n\n"
                f"Load the `{name}` skill using the `skill` tool (or read `.agents/skills/{name}/SKILL.md` directly if unavailable) and follow it:\n\n"
                "$ARGUMENTS\n"
            )
        else:
            cmd_content = (
                f"---\ndescription: {desc}\n---\n\n"
                f"Load the `{name}` skill using the `skill` tool (or read `.agents/skills/{name}/SKILL.md` directly if unavailable) and follow it in the current session:\n\n"
                "$ARGUMENTS\n"
            )
        planned.append((opencode_cmd_file, cmd_content))

    for target, _ in planned:
        if target.exists():
            raise ValueError(
                f"Refusing to overwrite existing file: {target.relative_to(root).as_posix()}"
            )

    if invocation == "explicit" and name in registry["commands"]:
        raise ValueError(f"Command already registered: {name}")

    created_paths: list[Path] = []
    created_dirs: list[Path] = []
    try:
        for target, content in planned:
            # Record newly created parent directories so rollback removes only what we created.
            missing_parents: list[Path] = []
            cur = target.parent
            while not cur.exists() and cur != root:
                missing_parents.append(cur)
                cur = cur.parent
            for folder in reversed(missing_parents):
                folder.mkdir(exist_ok=True)
                created_dirs.append(folder)
            _atomic_write_text(target, content)
            created_paths.append(target)

        skill_entry: dict[str, Any] = {
            "invocation": invocation,
            "access": access,
            "execution": execution,
        }
        if role is not None:
            skill_entry["role"] = role
        registry["skills"][name] = skill_entry
        registry["skills"] = dict(sorted(registry["skills"].items()))

        if invocation == "explicit":
            cmd_entry: dict[str, Any] = {"skill": name, "execution": execution}
            if role is not None:
                cmd_entry["role"] = role
            registry["commands"][name] = cmd_entry
            registry["commands"] = dict(sorted(registry["commands"].items()))

        atomic_write_json(root / REGISTRY_PATH, registry)
    except BaseException:
        for path in reversed(created_paths):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        for folder in reversed(created_dirs):
            try:
                if folder.exists() and not any(folder.iterdir()):
                    folder.rmdir()
            except OSError:
                pass
        raise

    return {
        "skill": name,
        "registry": REGISTRY_PATH.as_posix(),
        "created": [p.relative_to(root).as_posix() for p in created_paths],
    }
