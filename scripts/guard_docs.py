"""Documentation, instruction drift, and token/context budget guardrails."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from cli_help import COMMANDS
from guard_git import make_finding

SKIP_ROOT_DIRS = frozenset(
    {"repo", "worktrees", "scratch", "private", ".git", ".venv", "__pycache__"}
)
LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
WS_CMD_RE = re.compile(r"`ws(?:\s+--json)?\s+([a-z][a-z0-9-]*)\b")
SLASH_CMD_RE = re.compile(r"`/([a-z][a-z0-9-]*)`")
REVIEW_BY_RE = re.compile(r"^Review by:\s*(\d{4}-\d{2}-\d{2})\s*$")
KNOWLEDGE_ID_RE = re.compile(r"^((?:PREF|DEC|LES)-\d{3})-")
BUILTIN_SLASH_COMMANDS = frozenset(
    {
        "build",
        "clear",
        "compact",
        "connect",
        "help",
        "init",
        "model",
        "new",
        "plan",
        "sessions",
        "share",
        "status",
    }
)
PLACEHOLDER_WS_CMDS = frozenset({"command", "subcommand", "topic"})


def _slugify_heading(heading: str) -> str:
    slug = heading.strip().lower()
    slug = re.sub(r"`([^`]*)`", r"\1", slug)
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"\s+", "-", slug)
    return slug


def _heading_anchors(path: Path, cache: dict[Path, set[str]]) -> set[str]:
    if path not in cache:
        counts: dict[str, int] = {}
        anchors: set[str] = set()
        for line in path.read_text(encoding="utf8", errors="replace").splitlines():
            match = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
            if not match:
                continue
            base = _slugify_heading(match.group(1))
            idx = counts.get(base, 0)
            counts[base] = idx + 1
            anchors.add(base if idx == 0 else f"{base}-{idx}")
        cache[path] = anchors
    return cache[path]


def _workspace_markdown_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        if rel.parts and rel.parts[0] in SKIP_ROOT_DIRS:
            continue
        files.append(path)
    return files


def check_docs_integrity(
    root: Path, *, today: date | None = None
) -> list[dict[str, Any]]:
    """Validate Markdown links, anchors, documented commands, IDs, index, and imports."""
    findings: list[dict[str, Any]] = []
    current_day = today or date.today()
    md_files = _workspace_markdown_files(root)
    anchors_cache: dict[Path, set[str]] = {}

    # Load registered slash commands if skills.json exists.
    registered_slash: set[str] = set()
    skills_reg_path = root / "config/skills.json"
    if skills_reg_path.is_file():
        try:
            reg = json.loads(skills_reg_path.read_text(encoding="utf8"))
            if isinstance(reg, dict) and isinstance(reg.get("commands"), dict):
                registered_slash = set(reg["commands"])
        except json.JSONDecodeError:
            pass

    # 1. Relative links + heading fragments, documented ws & slash commands, overdue reviews.
    for path in md_files:
        rel = path.relative_to(root).as_posix()
        top_dir = path.relative_to(root).parts[0]
        check_commands = top_dir not in {"research", "planning", "tasks"}
        text = path.read_text(encoding="utf8", errors="replace")
        in_code = False
        for lineno, line in enumerate(text.splitlines(), 1):
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue

            # Overdue Review by dates (warning).
            rev_match = REVIEW_BY_RE.match(line.strip())
            if rev_match:
                try:
                    review_date = date.fromisoformat(rev_match.group(1))
                except ValueError:
                    review_date = None
                if review_date and review_date < current_day:
                    findings.append(
                        make_finding(
                            "docs.overdue-review",
                            "warning",
                            f"Review date {review_date.isoformat()} is overdue.",
                            "Reassess this document against the authoritative source and update or retire it.",
                            path=rel,
                            line=lineno,
                        )
                    )

            # Documented ws commands and slash commands.
            if check_commands:
                for m in WS_CMD_RE.finditer(line):
                    cmd = m.group(1)
                    if cmd not in COMMANDS and cmd not in PLACEHOLDER_WS_CMDS:
                        findings.append(
                            make_finding(
                                "docs.unknown-ws-command",
                                "error",
                                f"Documented command `ws {cmd}` does not exist in scripts/cli_help.py.",
                                "Update the documentation to a valid `ws` command or register the command in cli_help.py.",
                                path=rel,
                                line=lineno,
                            )
                        )
                if registered_slash:
                    for m in SLASH_CMD_RE.finditer(line):
                        sc = m.group(1)
                        if (
                            sc not in registered_slash
                            and sc not in BUILTIN_SLASH_COMMANDS
                        ):
                            findings.append(
                                make_finding(
                                    "docs.unknown-slash-command",
                                    "error",
                                    f"Documented slash command `/{sc}` is not registered in config/skills.json.",
                                    "Register the command in config/skills.json or remove the stale reference.",
                                    path=rel,
                                    line=lineno,
                                )
                            )

            # Relative Markdown links and heading anchors.
            stripped_inline = re.sub(r"`[^`]*`", "", line)
            for match in LINK_RE.finditer(stripped_inline):
                target = match.group(1)
                if target.startswith(("http://", "https://", "mailto:", "file://")):
                    continue
                path_part, _, frag = target.partition("#")
                dest = (
                    (path.parent / path_part).resolve() if path_part else path.resolve()
                )
                if not dest.exists():
                    findings.append(
                        make_finding(
                            "docs.broken-link",
                            "error",
                            f"Broken relative link target: {target}",
                            "Fix the relative link path or restore the missing target file.",
                            path=rel,
                            line=lineno,
                        )
                    )
                elif (
                    frag
                    and dest.is_file()
                    and dest.suffix.lower() == ".md"
                    and frag.lower() not in _heading_anchors(dest, anchors_cache)
                ):
                    findings.append(
                        make_finding(
                            "docs.broken-anchor",
                            "error",
                            f"Broken Markdown heading anchor '#{frag}' in link: {target}",
                            "Update the link fragment to match an existing heading in the target file.",
                            path=rel,
                            line=lineno,
                        )
                    )

    # 2. Client instruction imports (CLAUDE.md, GEMINI.md).
    for filename, expected in (
        ("CLAUDE.md", "@AGENTS.md"),
        ("GEMINI.md", "@./AGENTS.md"),
    ):
        file_path = root / filename
        if not file_path.is_file():
            findings.append(
                make_finding(
                    "docs.client-imports",
                    "error",
                    f"Missing client instruction import file: {filename}",
                    f"Create {filename} importing canonical workspace instructions ({expected}).",
                    path=filename,
                )
            )
        else:
            content = file_path.read_text(encoding="utf8").strip()
            if content != expected:
                findings.append(
                    make_finding(
                        "docs.client-imports",
                        "error",
                        f"{filename} must import canonical workspace instructions ({expected!r}), found {content!r}.",
                        f"Restore {filename} to `{expected}`.",
                        path=filename,
                    )
                )

    # 3. Duplicate knowledge IDs and unindexed durable knowledge notes.
    index_path = root / "knowledge/index.md"
    index_text = index_path.read_text(encoding="utf8") if index_path.is_file() else ""
    seen_ids: dict[str, str] = {}
    for folder in ("knowledge/preferences", "knowledge/decisions", "knowledge/lessons"):
        dir_path = root / folder
        if not dir_path.is_dir():
            continue
        for note in sorted(dir_path.glob("*.md")):
            rel = note.relative_to(root).as_posix()
            rel_from_knowledge = note.relative_to(root / "knowledge").as_posix()
            id_match = KNOWLEDGE_ID_RE.match(note.name)
            if id_match:
                kid = id_match.group(1)
                if kid in seen_ids:
                    findings.append(
                        make_finding(
                            "docs.duplicate-id",
                            "error",
                            f"Duplicate knowledge ID {kid} in {rel} (already used by {seen_ids[kid]}).",
                            "Assign the next unused sequential ID.",
                            path=rel,
                        )
                    )
                else:
                    seen_ids[kid] = rel
            if index_text and rel_from_knowledge not in index_text:
                findings.append(
                    make_finding(
                        "docs.unindexed-knowledge",
                        "error",
                        f"Durable knowledge note is not linked in knowledge/index.md: {rel}",
                        f"Add a relative link to `{rel_from_knowledge}` in knowledge/index.md.",
                        path="knowledge/index.md",
                    )
                )

    # 4. Orphaned task handoffs and duplicate task IDs in tasks/.
    tasks_dir = root / "tasks"
    if tasks_dir.is_dir():
        for handoff in sorted(tasks_dir.glob("*-handoff.md")):
            base_id = handoff.name.removesuffix("-handoff.md")
            if not (tasks_dir / f"{base_id}.md").is_file():
                rel = handoff.relative_to(root).as_posix()
                findings.append(
                    make_finding(
                        "docs.orphaned-handoff",
                        "error",
                        f"Orphaned handoff without matching task record: {rel}",
                        f"Restore tasks/{base_id}.md or retire the orphaned handoff with owner approval.",
                        path=rel,
                    )
                )

    return findings


def check_context_budgets(root: Path, budgets: dict[str, int]) -> list[dict[str, Any]]:
    """Enforce startup context budgets, skill description limits, and thin adapters."""
    findings: list[dict[str, Any]] = []
    startup_files = ("AGENTS.md", "knowledge/preferences/PREF-001-collaboration.md")
    startup_chars = sum(
        len((root / rel).read_text(encoding="utf8"))
        for rel in startup_files
        if (root / rel).is_file()
    )
    baseline = budgets.get("startup_chars_baseline", 7230)
    warn_pct = budgets.get("startup_warn_pct", 10)
    hard_max = budgets.get("startup_max_chars", 9500)
    warn_threshold = int(baseline * (1 + warn_pct / 100))

    if startup_chars > hard_max:
        findings.append(
            make_finding(
                "context.startup-budget",
                "error",
                f"Startup instructions ({startup_chars} chars) exceed hard cap ({hard_max} chars).",
                "Trim always-loaded instructions or deliberately review and update config/guard.json.",
                path="AGENTS.md",
            )
        )
    elif startup_chars > warn_threshold:
        pct = round((startup_chars - baseline) * 100 / max(baseline, 1), 1)
        findings.append(
            make_finding(
                "context.startup-growth",
                "warning",
                f"Startup instructions increased {pct}% over baseline ({startup_chars} vs {baseline} chars).",
                "Keep always-loaded startup text concise or adjust the baseline deliberately in config/guard.json.",
                path="AGENTS.md",
            )
        )

    desc_max = budgets.get("skill_description_max_chars", 220)
    total_desc_max = budgets.get("total_descriptions_max_chars", 2200)
    adapter_max = budgets.get("adapter_max_chars", 450)
    total_desc = 0
    paragraph_owners: dict[str, str] = {}

    for skill_path in sorted((root / ".agents/skills").glob("*/SKILL.md")):
        rel = skill_path.relative_to(root).as_posix()
        text = skill_path.read_text(encoding="utf8").replace("\r\n", "\n")
        header, _, body = text.partition("\n---\n")
        for line in header.splitlines():
            if line.startswith("description: "):
                desc = line.removeprefix("description: ").strip()
                total_desc += len(desc)
                if len(desc) > desc_max:
                    findings.append(
                        make_finding(
                            "context.skill-description-length",
                            "warning",
                            f"Skill description is {len(desc)} chars (limit {desc_max}).",
                            "Shorten the trigger description in frontmatter; keep details in the body.",
                            path=rel,
                        )
                    )
        # Detect large repeated instruction paragraphs across skills.
        for para in re.split(r"\n\s*\n", body.strip()):
            cleaned = " ".join(para.split())
            if len(cleaned) < 160:
                continue
            prev = paragraph_owners.get(cleaned)
            if prev and prev != rel:
                findings.append(
                    make_finding(
                        "context.duplicate-skill-block",
                        "warning",
                        f"Large repeated instruction block duplicated across {prev} and {rel}.",
                        "Move shared guidance into a single workflow doc and link to it instead of duplicating.",
                        path=rel,
                    )
                )
            else:
                paragraph_owners[cleaned] = rel

    if total_desc > total_desc_max:
        findings.append(
            make_finding(
                "context.total-descriptions-budget",
                "warning",
                f"Total skill descriptions ({total_desc} chars) exceed budget ({total_desc_max} chars).",
                "Tighten skill descriptions or deliberately update config/guard.json.",
                path="config/guard.json",
            )
        )

    for client_dir in (".claude/skills", ".opencode/skills"):
        for adapter in sorted((root / client_dir).glob("*/SKILL.md")):
            size = len(adapter.read_text(encoding="utf8"))
            if size > adapter_max:
                rel = adapter.relative_to(root).as_posix()
                findings.append(
                    make_finding(
                        "context.duplicate-adapter-body",
                        "error",
                        f"Client adapter {rel} is {size} chars (limit {adapter_max}); adapters must stay thin pointers.",
                        "Keep instructions in .agents/skills/<name>/SKILL.md and keep client adapters as thin pointers.",
                        path=rel,
                    )
                )

    return findings
