from uuid import uuid4

from workspace_day import check, invoke


def parallel_day(root, env, git, snapshot):
    base = git(root, "rev-parse", "HEAD")
    left, right = (root.parent / side for side in ("left", "right"))
    for path in (left, right):
        git(root, "worktree", "add", "-q", "-b", path.name, str(path), base)

    def commit(path, name, text):
        (path / name).write_text(text, encoding="utf8")
        git(path, "add", "--", name)
        git(
            path,
            "-c",
            "user.name=Writer",
            "-c",
            "user.email=writer@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )
        return git(path, "rev-parse", "HEAD")

    prefix = uuid4().hex
    first = f"docs/{prefix}-left.md"
    second = f"{prefix}-right.md"
    a = commit(left, first, f"[right]({second})")
    check(not (right / first).exists(), "writer isolation")
    b = commit(right, "docs/" + second, "Second contribution")
    before = snapshot(root)
    check(
        "PASS combined tree" in invoke(root, env, "combine", base, a, b),
        "combined verification",
    )
    invoke(root, env, "combine", b, a, b, code=1)
    check(before == snapshot(root), "integration changed source")
    conflict = commit(right, first, "Conflict")
    check(
        first in invoke(root, env, "combine", base, a, conflict, code=1),
        "conflict path",
    )
    check(
        git(left, "rev-parse", "HEAD") == a
        and git(right, "rev-parse", "HEAD") == conflict,
        "writer refs moved",
    )
    print("PASS isolated writers, combined full verification and conflict rejection")
    malformed = commit(right, "tasks/P3-001.md", "\nbody-only")
    check(
        "body-only" not in invoke(right, env, "remote", "P3-001", malformed, code=1),
        "untitled task exposed body",
    )
