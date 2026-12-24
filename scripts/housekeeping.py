"""Read-only workspace inventory. Keep file contents and remote URLs out of reports."""
import os
import subprocess

from maintenance import git, git_warnings, record_warnings


def remote_check(repo, remote):
    """Compare standard remote-tracking refs without refreshing or pruning them."""
    try:
        spec = git(repo, "config", "--get-all", f"remote.{remote}.fetch").splitlines()
        if spec != [f"+refs/heads/*:refs/remotes/{remote}/*"]:
            return {"error": "Nonstandard fetch mapping. Review tracking refs manually."}
        raw = subprocess.run(
            ["git", "ls-remote", "--heads", "--", remote], cwd=repo, timeout=20,
            env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never"),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=True, text=True, encoding="utf8", errors="replace",
        ).stdout
        live = {name.removeprefix("refs/heads/"): oid
                for oid, name in (line.split() for line in raw.splitlines())}
        prefix = f"refs/remotes/{remote}/"
        lines = git(repo, "for-each-ref", "--format=%(objectname) %(refname) %(symref)", prefix)
        cached = {}
        for line in lines.splitlines():
            oid, name, symbolic = line.split(" ", 2)
            if not symbolic:
                cached[name.removeprefix(prefix)] = oid
        return {"missing": sorted(cached.keys() - live.keys()),
                "changed": sorted(k for k in cached.keys() & live.keys() if cached[k] != live[k]),
                "new": sorted(live.keys() - cached.keys())}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"error": "Remote comparison unavailable. Check access and retry."}


def build_warnings(repo):
    tracked = git(repo, "ls-files", "-z").split("\0")
    count = sum(name.lower().endswith(".exe") for name in tracked)
    if count:
        yield f"{count} tracked .exe file(s). Verify whether these belong in source control."
    if "Cargo.toml" not in tracked:
        return
    # A timestamp is a hint only. Never run discovered binaries or build scripts.
    for profile in ("debug", "release"):
        folder = repo / "target" / profile
        if not folder.is_dir() or folder.resolve() != folder:
            continue
        for binary in sorted(folder.glob("*.exe")):
            if binary.resolve() != binary or not binary.is_file():
                continue
            built = binary.stat().st_mtime_ns
            for name in tracked:
                if not name.endswith((".rs", ".py", "Cargo.lock", "Cargo.toml")):
                    continue
                source = repo / name
                if source.resolve() == source and source.is_file() and source.stat().st_mtime_ns > built:
                    yield f"{binary.relative_to(repo).as_posix()!r} predates a tracked build input. Verify before use."
                    break


def inventory(repo, remote, default, online):
    # Porcelain v2 with NUL delimiters handles spaces and newlines in filenames.
    raw = git(repo, "status", "--porcelain=v2", "--branch", "--show-stash",
              "--untracked-files=normal", "--ahead-behind", "--no-renames", "-z").split("\0")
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
    merged = git(repo, "for-each-ref", f"--merged=refs/remotes/{target}",
                 "--format=%(refname:strip=2)", "refs/heads").splitlines()
    candidates = sorted(set(merged) - {branch, default})
    tags = git(repo, "tag", "--points-at", "HEAD").splitlines()
    notes = []
    if staged or unstaged or untracked:
        notes.append(f"Local edits ({staged} staged, {unstaged} unstaged, {untracked} untracked entries)")
    if ahead is None:
        notes.append("No usable upstream. Check tracking configuration.")
    elif ahead or behind:
        notes.append(f"{ahead} ahead, {behind} behind {upstream} (cached)")
    if linked or stashes:
        notes.append(f"{linked} linked worktrees, {stashes} stashes. Check ownership.")
    if candidates:
        notes.append(f"Other local branches contained in {target}: " + ", ".join(candidates))
    notes.extend(git_warnings(repo, target))
    notes.extend(build_warnings(repo))
    comparison = remote_check(repo, remote) if online else None
    if comparison:
        if "error" in comparison:
            notes.append(comparison["error"])
        else:
            for group, label in [("missing", "Absent from advertised heads"),
                                 ("changed", "Cached tip differs"), ("new", "Uncached heads")]:
                if comparison[group]:
                    notes.append(f"{remote} {label}: " + ", ".join(comparison[group]))
    return dict(branch=branch, revision=headers["branch.oid"], tags=tags, upstream=upstream,
                ahead=ahead, behind=behind, staged=staged, unstaged=unstaged, untracked=untracked,
                linked_worktrees=linked, stashes=stashes, merged_branches=candidates,
                remote=remote, comparison=comparison, findings=notes)


def report(root, projects, accepted, online):
    print("Housekeeping | read-only |", "live Git heads" if online else "offline, cached refs")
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
    scratch = root / "scratch"
    if scratch.resolve() != scratch:
        raise ValueError("Unsafe scratch path")
    entries = list(scratch.iterdir())
    loose = sum(not item.is_dir() or item.is_symlink() for item in entries)
    if loose:
        notes.append(f"{loose} loose scratch entries. Check ownership before cleanup.")
    for note in notes:
        print("REVIEW", note)
    total = len(notes) + sum(len(row["findings"]) for row in repositories.values())
    print(f"{total} {'finding' if total == 1 else 'findings'} | "
          f"{len(entries)} scratch entries | workflows/housekeeping.md")
    if incomplete:
        print("Remote comparison incomplete. Review the unavailable checks above.")
    return dict(repositories=repositories, online=online, complete=not incomplete,
                scratch_entries=len(entries), findings=notes, finding_count=total)
