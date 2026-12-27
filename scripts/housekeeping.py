"""Read-only workspace inventory. Keep file contents and remote URLs out of reports."""

import os
import re
import subprocess

from maintenance import git, git_warnings, record_warnings


def remote_check(repo, remote, default):
    """Compare standard remote-tracking refs without refreshing or pruning them."""
    try:
        spec = git(repo, "config", "--get-all", f"remote.{remote}.fetch").splitlines()
        if spec != [f"+refs/heads/*:refs/remotes/{remote}/*"]:
            return {
                "error": "Nonstandard fetch mapping. Review tracking refs manually."
            }
        raw = subprocess.run(
            ["git", "ls-remote", "--heads", "--", remote],
            cwd=repo,
            timeout=20,
            env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never"),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            text=True,
            encoding="utf8",
            errors="replace",
        ).stdout
        live = {
            name.removeprefix("refs/heads/"): oid
            for oid, name in (line.split() for line in raw.splitlines())
        }
        prefix = f"refs/remotes/{remote}/"
        lines = git(
            repo, "for-each-ref", "--format=%(objectname) %(refname) %(symref)", prefix
        )
        cached = {}
        for line in lines.splitlines():
            oid, name, symbolic = line.split(" ", 2)
            if not symbolic:
                cached[name.removeprefix(prefix)] = oid
        missing = sorted(cached.keys() - live.keys())
        contained = []
        if default in live and cached.get(default) == live[default]:
            merged = git(
                repo,
                "for-each-ref",
                f"--merged={live[default]}",
                "--format=%(refname:strip=3)",
                prefix,
            ).splitlines()
            contained = sorted(set(missing).intersection(merged))
        return {
            "missing": missing,
            "missing_merged": contained,
            "changed": sorted(
                k for k in cached.keys() & live.keys() if cached[k] != live[k]
            ),
            "new": sorted(live.keys() - cached.keys()),
        }
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"error": "Remote comparison unavailable. Check access and retry."}


def _binary_predates_sources(repo, binary, tracked, suffixes):
    built = binary.stat().st_mtime_ns
    for name in tracked:
        if not name.endswith(suffixes):
            continue
        source = repo / name
        if (
            source.resolve() == source
            and source.is_file()
            and source.stat().st_mtime_ns > built
        ):
            return True
    return False


def tag_warnings(repo, tags):
    lightweight = [
        tag
        for tag in tags
        if re.fullmatch(r"v\d+\.\d+\.\d+(?:[-+].+)?", tag)
        and git(repo, "cat-file", "-t", f"refs/tags/{tag}").strip() != "tag"
    ]
    if lightweight:
        yield (
            "Lightweight release tag(s) at HEAD: "
            + ", ".join(lightweight)
            + ". Prefer annotated tags per PREF-003."
        )


def build_warnings(repo):
    tracked = git(repo, "ls-files", "-z").split("\0")
    count = sum(name.lower().endswith(".exe") for name in tracked)
    if count:
        yield f"{count} tracked .exe file(s). Verify whether these belong in source control."
    # A timestamp is a hint only. Never run discovered binaries or build scripts.
    if "Cargo.toml" in tracked:
        for profile in ("debug", "release"):
            folder = repo / "target" / profile
            if not folder.is_dir() or folder.resolve() != folder:
                continue
            for binary in sorted(folder.glob("*.exe")):
                if binary.resolve() != binary or not binary.is_file():
                    continue
                if _binary_predates_sources(
                    repo, binary, tracked, (".rs", ".py", "Cargo.lock", "Cargo.toml")
                ):
                    yield f"{binary.relative_to(repo).as_posix()!r} predates a tracked build input. Verify before use."
    if "go.mod" in tracked:
        folder = repo / "bin"
        if not folder.is_dir() or folder.resolve() != folder:
            return
        cmds = {
            parts[1]
            for name in tracked
            if len(parts := name.split("/")) >= 3 and parts[0] == "cmd"
        }
        for binary in sorted(folder.iterdir()):
            if binary.resolve() != binary or not binary.is_file():
                continue
            if binary.suffix.lower() != ".exe" and binary.name not in cmds:
                continue
            rel = binary.relative_to(repo).as_posix()
            if cmds and binary.stem not in cmds:
                yield f"{rel!r} has no matching cmd/ package. Verify whether it is obsolete."
                continue
            if _binary_predates_sources(
                repo, binary, tracked, (".go", "go.mod", "go.sum")
            ):
                yield f"{rel!r} predates a tracked build input. Verify before use."


def inventory(repo, remote, default, online):
    # Porcelain v2 with NUL delimiters handles spaces and newlines in filenames.
    raw = git(
        repo,
        "status",
        "--porcelain=v2",
        "--branch",
        "--show-stash",
        "--untracked-files=normal",
        "--ahead-behind",
        "--no-renames",
        "-z",
    ).split("\0")
    headers = {}
    staged = unstaged = untracked = 0
    for row in raw:
        if row.startswith("# "):
            key, _, value = row[2:].partition(" ")
            headers[key] = value
        elif row.startswith("? "):
            untracked += 1
        elif row.startswith(("1 ", "u ")):
            staged += row[2] != "."
            unstaged += row[3] != "."
    branch = headers["branch.head"]
    upstream = headers.get("branch.upstream")
    ahead = behind = None
    if "branch.ab" in headers:
        ahead, behind = (abs(int(n)) for n in headers["branch.ab"].split())
    target = f"{remote}/{default}"
    trees = git(repo, "worktree", "list", "--porcelain").splitlines()
    linked = sum(line.startswith("worktree ") for line in trees) - 1
    stashes = int(headers.get("stash", 0))
    merged = git(
        repo,
        "for-each-ref",
        f"--merged=refs/remotes/{target}",
        "--format=%(refname:strip=2)",
        "refs/heads",
    ).splitlines()
    candidates = sorted(set(merged) - {branch, default})
    tags = git(repo, "tag", "--points-at", "HEAD").splitlines()
    notes = []
    if staged or unstaged or untracked:
        notes.append(
            f"Local edits ({staged} staged, {unstaged} unstaged, {untracked} untracked entries)"
        )
    if ahead is None:
        notes.append("No usable upstream. Check tracking configuration.")
    elif ahead or behind:
        notes.append(f"{ahead} ahead, {behind} behind {upstream} (cached)")
    if linked or stashes:
        notes.append(f"{linked} linked worktrees, {stashes} stashes. Check ownership.")
    if candidates:
        notes.append(
            f"Other local branches contained in {target}: " + ", ".join(candidates)
        )
    notes.extend(git_warnings(repo, target))
    notes.extend(build_warnings(repo))
    notes.extend(tag_warnings(repo, tags))
    comparison = remote_check(repo, remote, default) if online else None
    if comparison:
        if "error" in comparison:
            notes.append(comparison["error"])
        else:
            for group, label in [
                ("missing", "Absent from advertised heads"),
                ("changed", "Cached tip differs"),
                ("new", "Uncached heads"),
            ]:
                if comparison[group]:
                    names = [
                        name
                        + (
                            " (merged)"
                            if group == "missing"
                            and name in comparison["missing_merged"]
                            else ""
                        )
                        for name in comparison[group]
                    ]
                    notes.append(f"{remote} {label}: " + ", ".join(names))
    return {
        "branch": branch,
        "revision": headers["branch.oid"],
        "tags": tags,
        "upstream": upstream,
        "ahead": ahead,
        "behind": behind,
        "staged": staged,
        "unstaged": unstaged,
        "untracked": untracked,
        "linked_worktrees": linked,
        "stashes": stashes,
        "merged_branches": candidates,
        "remote": remote,
        "comparison": comparison,
        "findings": notes,
    }


def task_findings(row, merged):
    task = row["id"]
    if row["warnings"]:
        yield f"{task}: inconsistent task evidence. Inspect ws task next {task}."
    if row["outcome"] == "delivered":
        if row["stage"] in ("verified", "awaiting-acceptance"):
            yield f"{task}: delivered with checkpoint {row['stage']}. Verify review or acceptance."
        return
    if row["outcome"] == "unknown":
        return
    if row["stage"] == "accepted" or row["acceptance"] == "recorded":
        yield f"{task}: accepted but task record is still open."
    if row["pending_approval"]:
        return
    for url, number in merged.items():
        if re.search(re.escape(url) + r"(?![0-9])", row["evidence"]):
            yield f"{task}: open record cites merged PR #{number}. Check remaining scope."


def merged_prs(repo, remote, default):
    # Only match evidence for this repository. Do not print or contact URLs from tasks.
    try:
        url = git(repo, "remote", "get-url", remote).strip().removesuffix(".git")
    except subprocess.CalledProcessError:
        return {}
    match = re.fullmatch(
        r"(?:https://github.com/|git@github.com:)([\w.-]+/[\w.-]+)", url
    )
    if not match:
        return {}
    ref = f"refs/remotes/{remote}/{default}"
    if not git(repo, "for-each-ref", "--format=%(objectname)", ref).strip():
        return {}
    subjects = git(repo, "log", "-200", "--first-parent", "--format=%s", ref, "--")
    numbers = re.findall(
        r"^Merge pull request #(\d+)\b|\(#(\d+)\)$", subjects, re.MULTILINE
    )
    return {f"https://github.com/{match[1]}/pull/{a or b}": a or b for a, b in numbers}


def report(root, projects, accepted, online, task_details):
    print(
        "Housekeeping | read-only |",
        "live Git heads" if online else "offline, cached refs",
    )
    repositories = {}
    incomplete = False
    for name, remote, branch in projects:
        repo = root / name
        if repo.resolve() != repo:
            raise ValueError(f"Unsafe project path: {name}")
        row = inventory(repo, remote, branch, online)
        repositories[name] = row
        incomplete |= "error" in (row["comparison"] or {})
        tags = "  " + ", ".join(row["tags"]) if row["tags"] else ""
        print(f"{name}  {row['branch']}  {row['revision'][:8]}{tags}")
        for note in row["findings"]:
            print("  REVIEW", note)
    notes = list(record_warnings(root, accepted))
    rows = list(task_details)
    for name, remote, branch in projects:
        merged = merged_prs(root / name, remote, branch)
        for task in rows:
            if (task["repository"] or ".") == name:
                notes.extend(task_findings(task, merged))
    scratch = root / "scratch"
    if scratch.resolve() != scratch:
        raise ValueError("Unsafe scratch path")
    entries = list(scratch.iterdir())
    loose = sum(not item.is_dir() or item.is_symlink() for item in entries)
    undocumented = sum(
        item.is_dir()
        and item.resolve() == item
        and re.fullmatch(r"[A-Z][A-Z0-9]*-[0-9]+", item.name) is not None
        and not (item / "README.md").is_file()
        for item in entries
    )
    if undocumented:
        notes.append(
            f"{undocumented} task scratch folders lack README.md retention notes."
        )
    if loose:
        notes.append(f"{loose} loose scratch entries. Check ownership before cleanup.")
    for note in notes:
        print("REVIEW", note)
    total = len(notes) + sum(len(row["findings"]) for row in repositories.values())
    print(
        f"{total} {'finding' if total == 1 else 'findings'} | "
        f"{len(entries)} scratch entries | workflows/housekeeping.md"
    )
    if incomplete:
        print("Remote comparison incomplete. Review the unavailable checks above.")
    return {
        "repositories": repositories,
        "online": online,
        "complete": not incomplete,
        "scratch_entries": len(entries),
        "findings": notes,
        "finding_count": total,
    }
