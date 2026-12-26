"""Offline advisory checks for the workspace's block-style YAML conventions."""

import re

USES = re.compile(r"""^\s*(?:-\s+)?uses:\s*['"]?([^'"\s#]+)['"]?\s*(?:#(.*))?$""")
PIN = re.compile(r"[^@]+@[a-fA-F0-9]{40}")


def _github_actions_entry_lines(body):
    # Keep the directory and schedule scoped to the same update entry.
    entries = re.split(r"(?m)^\s*-\s+package-ecosystem:\s*", body)
    for entry in entries[1:]:
        lines = [
            line.partition("#")[0].strip().replace('"', "").replace("'", "")
            for line in entry.splitlines()
        ]
        if lines and lines[0] == "github-actions" and "directory: /" in lines:
            return lines
    return None


def weekly_updates(body):
    lines = _github_actions_entry_lines(body)
    return bool(
        lines
        and "schedule:" in lines
        and "interval: weekly" in lines
        and "open-pull-requests-limit: 0" not in lines
    )


def has_cooldown(body):
    lines = _github_actions_entry_lines(body)
    return bool(
        lines
        and "cooldown:" in lines
        and any(line.startswith("default-days:") for line in lines)
    )


def uses_pull_request_target(body):
    on_indent = block = None
    for line in body.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if block is not None and indent > block:
            continue
        block = indent if re.search(r":\s*[>|][-+]?\s*(?:#.*)?$", line) else None
        text = line.partition("#")[0].strip()
        if on_indent is not None and indent <= on_indent:
            on_indent = None
        if on_indent is None:
            if re.match(r"^on\s*:", text):
                rest = text.split(":", 1)[1].strip()
                if re.search(r"\bpull_request_target\b", rest):
                    return True
                if not rest:
                    on_indent = indent
            continue
        if re.match(r"^pull_request_target\s*:", text):
            return True
    return False


def missing_tag_trigger(body):
    on_indent = push_indent = block = None
    saw_push = saw_tags = saw_paths = False
    for line in body.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if block is not None and indent > block:
            continue
        block = indent if re.search(r":\s*[>|][-+]?\s*(?:#.*)?$", line) else None
        text = line.partition("#")[0].strip()
        if on_indent is not None and indent <= on_indent:
            if push_indent is not None and not saw_tags and not saw_paths:
                return True
            on_indent = push_indent = None
        if push_indent is not None and indent <= push_indent:
            if not saw_tags and not saw_paths:
                return True
            push_indent = None
        if on_indent is None:
            if re.match(r"^on\s*:", text):
                rest = text.split(":", 1)[1].strip()
                if not rest:
                    on_indent = indent
            continue
        if push_indent is None:
            if re.match(r"^push\s*:", text):
                saw_push = True
                saw_tags = saw_paths = False
                rest = text.split(":", 1)[1].strip()
                if rest.startswith("{"):
                    if not re.search(r"\b(?:tags|paths)\s*:", rest):
                        return True
                    saw_tags = True
                elif not rest:
                    push_indent = indent
                else:
                    return True
            continue
        if re.match(r"^tags\s*:", text):
            saw_tags = True
        elif re.match(r"^paths\s*:", text):
            saw_paths = True
    return saw_push and push_indent is not None and not saw_tags and not saw_paths


def warnings_for(repo):
    repo = repo.resolve()  # Windows temporary directories can use short aliases.
    github = repo / ".github"
    workflows = sorted(
        p
        for p in (github / "workflows").glob("*")
        if p.suffix in {".yaml", ".yml"} and p.is_file()
    )
    if not workflows:
        return
    config = next(
        (
            p
            for p in (github / "dependabot.yml", github / "dependabot.yaml")
            if p.is_file()
        ),
        github / "dependabot.yml",
    )
    if not any(
        p.name in {"dependabot-auto-merge.yml", "dependabot-auto-merge.yaml"}
        for p in workflows
    ):
        yield ".github/workflows/dependabot-auto-merge.yml missing Dependabot auto-merge workflow"
    for path in [config, *workflows]:
        label = path.relative_to(repo).as_posix()
        if not path.resolve().is_relative_to(repo):
            yield f"{label} skipped external link"
            continue
        try:
            body = path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            yield f"{label} missing weekly github-actions updates"
            continue
        except (OSError, UnicodeError):
            yield f"{label} could not read configuration"
            continue
        if path == config:
            if not weekly_updates(body):
                yield f"{label} verify weekly github-actions updates for /"
            elif not has_cooldown(body):
                yield f"{label} add cooldown (e.g. default-days: 7) for github-actions"
            continue
        if missing_tag_trigger(body):
            yield f"{label} add a tags trigger under on.push (e.g. tags: ['*'])"
        pr_target = uses_pull_request_target(body)
        block = None
        for number, line in enumerate(body.splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            indent = len(line) - len(line.lstrip())
            if block is not None and indent > block:
                continue
            block = indent if re.search(r":\s*[>|][-+]?\s*(?:#.*)?$", line) else None
            match = USES.match(line)
            if not match or match[1].startswith(("./", "docker://")):
                continue
            if pr_target and match[1].startswith("actions/checkout@"):
                yield f"{label}:{number} do not run actions/checkout in a pull_request_target workflow"
            if not PIN.fullmatch(match[1]):
                yield f"{label}:{number} pin external action to a full commit SHA"
            elif not re.search(r"\bv?\d+\.\d+\.\d+\b", match[2] or ""):
                yield f"{label}:{number} add a release comment such as # v1.2.3"
