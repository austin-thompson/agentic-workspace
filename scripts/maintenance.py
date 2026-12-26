"""Read-only maintenance hints based on local refs and explicit record fields."""

import os
import re
import shutil
import subprocess
import tempfile
from datetime import date, datetime


def _find_executable(name, path=None):
    raw = os.environ.get("PATH", "") if path is None else path
    for entry in raw.split(os.pathsep):
        entry = entry.strip('"').strip()
        if not entry or (os.name == "nt" and os.path.normpath(entry) == "."):
            continue
        match = shutil.which(os.path.join(entry, name))
        if match:
            return match
    return None


def gh_status(path=None):
    gh = _find_executable("gh", path=path)
    if not gh:
        return "gh not installed (optional, for hosted PR workflows)"
    stripped = {
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GH_ENTERPRISE_TOKEN",
        "GITHUB_ENTERPRISE_TOKEN",
        "GH_HOST",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() not in stripped}
    env.update(GH_NO_UPDATE_NOTIFIER="1", GH_PROMPT_DISABLED="1")
    try:
        with tempfile.TemporaryDirectory(prefix="ws-gh-") as tmp:
            env["GH_CONFIG_DIR"] = os.path.join(tmp, "gh")
            result = subprocess.run(
                [gh, "--version"],
                capture_output=True,
                text=True,
                encoding="utf8",
                errors="replace",
                env=env,
                stdin=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
    except (OSError, subprocess.SubprocessError):
        result = None
    line = (
        next((s.strip() for s in result.stdout.splitlines() if s.strip()), "")
        if result and result.returncode == 0 and result.stdout
        else ""
    )
    return (
        line or "WARN gh on PATH failed --version (optional, for hosted PR workflows)"
    )


def git(repo, *args):
    return subprocess.run(
        ["git", "--no-optional-locks", *args], cwd=repo, check=True, capture_output=True
    ).stdout.decode("utf8", "replace")


def git_warnings(repo, target):
    try:
        refs = git(
            repo,
            "for-each-ref",
            "--format=%(refname:short) %(upstream:trackshort)",
            "refs/heads",
        )
        for line in refs.splitlines():
            if line.endswith(" <>"):
                yield f"branch {line[:-3]} diverged from its upstream"

        ref = "refs/remotes/" + target
        merged = set(
            git(
                repo,
                "for-each-ref",
                "--merged=" + ref,
                "--format=%(refname)",
                "refs/heads",
            ).splitlines()
        )
        try:
            listing = git(repo, "worktree", "list", "--porcelain", "-z")
        except subprocess.CalledProcessError as error:
            if error.returncode != 129:
                raise
            # Older Git (including Ubuntu 22.04's 2.34) quotes unusual paths.
            listing = git(repo, "worktree", "list", "--porcelain").replace("\n", "\0")
        trees = listing.split("\0\0")
        for tree in trees[1:]:
            for field in tree.split("\0"):
                branch = field.removeprefix("branch ")
                if (
                    branch in merged
                    and branch != "refs/heads/" + target.split("/", 1)[1]
                ):
                    name = branch.removeprefix("refs/heads/")
                    yield f"linked worktree {name} is contained in {target}. Check local edits before cleanup"

        # Compare only paths that changed upstream relative to the checked-out commit.
        diff = (
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            "--name-only",
            "-z",
        )
        raw = git(
            repo,
            "diff",
            "--raw",
            "--no-abbrev",
            "--no-renames",
            "-z",
            "HEAD",
            ref,
            "--",
        )
        fields = raw.split("\0")
        entries = {}
        for header, name in zip(fields[::2], fields[1::2]):
            _, mode, _, blob, status = header.split()
            if mode in ("100644", "100755", "000000"):
                entries[name] = (mode, blob, status)
        changed = set(entries)
        if not changed:
            return
        different = set(git(repo, *diff, ref, "--").split("\0"))
        staged = set(git(repo, *diff, "--cached", "HEAD", "--").split("\0"))
        staged_diff = set(git(repo, *diff, "--cached", ref, "--").split("\0"))
        # Never suggest discarding a distinct staged version.
        matches = changed - different - (staged & staged_diff)
        untracked = set(
            git(repo, "ls-files", "-z", "--others", "--exclude-standard").split("\0")
        )
        matches -= untracked
        for name in (changed & untracked) - staged:
            mode, blob, status = entries[name]
            path = repo / name
            if (
                status != "A"
                or mode != "100644"
                or path.resolve() != path
                or not path.is_file()
                or path.stat().st_size > 1048576
            ):
                continue
            if git(repo, "hash-object", "--no-filters", "--", name).strip() == blob:
                matches.add(name)
        for name in sorted(matches):
            path = repo / name
            if entries[name][2] == "D" and (path.exists() or path.is_symlink()):
                continue
            yield f"{name!r} matches {target}. Review before reconciling"
    except (OSError, subprocess.CalledProcessError):
        yield f"could not check Git maintenance against {target}. Verify local tracking refs"


def record_warnings(root, accepted):
    for folder in ("tasks", "planning"):
        for path in sorted((root / folder).glob("*.md")):
            label = path.relative_to(root).as_posix()
            try:
                if path.resolve() != path:
                    continue
                body = path.read_text(encoding="utf8")
                complete = re.search(
                    r"^Status: (complete|accepted|done)\s*$",
                    body,
                    re.IGNORECASE | re.MULTILINE,
                )
                if (
                    folder == "tasks"
                    and path.with_name(path.stem + "-handoff.md").is_file()
                    and (complete or accepted(path.stem))
                ):
                    yield f"{label[:-3]}-handoff.md remains after completion. Retire or reassign it"
                    continue
                if complete:
                    continue
                today = datetime.now().astimezone().date()
                for value in re.findall(r"^Review by: ([^\n]*)", body, re.MULTILINE):
                    if date.fromisoformat(value.strip()) < today:
                        yield f"{label} overdue for review since {value.strip()}"
            except ValueError:
                yield f"{label} check review date (YYYY-MM-DD) or task state"
            except (OSError, subprocess.CalledProcessError):
                yield f"{label} could not inspect record"
