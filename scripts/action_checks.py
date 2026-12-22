"""Offline advisory checks for the workspace's block-style YAML conventions."""
import re

USES = re.compile(r"""^\s*(?:-\s+)?uses:\s*['"]?([^'"\s#]+)['"]?\s*(?:#(.*))?$""")
PIN = re.compile(r"[^@]+@[a-fA-F0-9]{40}")


def weekly_updates(body):
    # Keep the directory and schedule scoped to the same update entry.
    entries = re.split(r"(?m)^\s*-\s+package-ecosystem:\s*", body)
    for entry in entries[1:]:
        lines = [line.partition("#")[0].strip().replace('"', "").replace("'", "")
                 for line in entry.splitlines()]
        if (lines and lines[0] == "github-actions" and "directory: /" in lines
                and "schedule:" in lines and "interval: weekly" in lines
                and "open-pull-requests-limit: 0" not in lines):
            return True
    return False


def warnings_for(repo):
    repo = repo.resolve()  # Windows temporary directories can use short aliases.
    github = repo / ".github"
    workflows = sorted(p for p in (github / "workflows").glob("*")
                       if p.suffix in {".yaml", ".yml"} and p.is_file())
    if not workflows:
        return
    config = next((p for p in (github / "dependabot.yml", github / "dependabot.yaml")
                   if p.is_file()), github / "dependabot.yml")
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
            continue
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
            if not PIN.fullmatch(match[1]):
                yield f"{label}:{number} pin external action to a full commit SHA"
            elif not re.search(r"\bv?\d+\.\d+\.\d+\b", match[2] or ""):
                yield f"{label}:{number} add a release comment such as # v1.2.3"
