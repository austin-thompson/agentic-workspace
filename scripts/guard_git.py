"""Git boundary, staged content, security, branch/PR and protected-policy guardrails."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from pr_brief import should_generate_brief
from ws_io import find_personal_path, git_run, normalize_rel_path

DEFAULT_BRANCHES = frozenset({"main", "master"})
CONVENTIONAL_TYPES = (
    "feat",
    "fix",
    "refactor",
    "perf",
    "docs",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
)
BRANCH_NAME_RE = re.compile(
    rf"^(?:{'|'.join(CONVENTIONAL_TYPES)})/[a-z0-9]+(?:-[a-z0-9]+)*$"
)
CONVENTIONAL_SUBJECT_RE = re.compile(
    rf"^(?:{'|'.join(CONVENTIONAL_TYPES)})(?:\([a-z0-9._/-]+\))?!?: [a-z0-9].*"
)
EPHEMERAL_TASK_ID_RE = re.compile(r"\bP[0-9]+-[0-9]{3}\b")
CONFLICT_MARKER_RE = re.compile(r"^(?:<{7}|={7}|>{7})(?:\s|$)")
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("GitHub personal access token", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("AWS access key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "Private key block",
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    ),
)
PRIVATE_PREFIXES = ("repo/", "worktrees/", "scratch/", "private/", "local/")
PRIVATE_EXACT = frozenset({"config/local.yaml", "service.json", "auth.json"})
SECRET_EXTS = frozenset({".pem", ".key", ".p12", ".pfx"})
BINARY_ASSET_EXTS = frozenset(
    {".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp"}
)
SHARED_PATH_PREFIXES = (
    ".agents/",
    ".claude/",
    ".opencode/",
    "workflows/",
    "docs/",
    "config/",
    "knowledge/",
)
SHARED_ROOT_FILES = frozenset({"README.md", "AGENTS.md"})
BLANKET_SUPPRESSION_RE = re.compile(
    r"#\s*(?:noqa(?:\s*$|\s+#)|ruff:\s*noqa(?:\s*$|\s+#)|type:\s*ignore(?:\s*$|\s+#))"
)
ACTION_USES_RE = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)")
ACTION_SHA_PIN_RE = re.compile(r"@([0-9a-f]{40})$")
LARGE_DELETION_THRESHOLD = 500


def make_finding(
    rule: str,
    severity: str,
    message: str,
    fix: str,
    *,
    path: str | None = None,
    line: int | None = None,
) -> dict[str, Any]:
    return {
        "rule": rule,
        "severity": severity,
        "path": path,
        "line": line,
        "message": message,
        "fix": fix,
    }


def _is_private_or_secret_path(rel_posix: str) -> bool:
    norm = normalize_rel_path(rel_posix)
    if norm in PRIVATE_EXACT or norm.startswith(PRIVATE_PREFIXES):
        return True
    name = Path(norm).name.lower()
    if name in ("service.json", "auth.json"):
        return True
    if (name == ".env" or name.startswith(".env.")) and name != ".env.example":
        return True
    return Path(norm).suffix.lower() in SECRET_EXTS


def _is_shared_doc_or_config(rel_posix: str) -> bool:
    norm = normalize_rel_path(rel_posix)
    return norm in SHARED_ROOT_FILES or norm.startswith(SHARED_PATH_PREFIXES)


def _parse_added_diff_lines(diff_text: str) -> list[tuple[str, int, str]]:
    """Return (path, new_line_number, added_line_text) from unified diff output."""
    results: list[tuple[str, int, str]] = []
    current_path = ""
    current_line = 0
    for raw in diff_text.splitlines():
        if raw.startswith("+++ b/"):
            current_path = raw[6:].strip()
            continue
        if raw.startswith("@@ "):
            match = re.search(r"\+(\d+)", raw)
            current_line = int(match.group(1)) if match else 1
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            results.append((current_path, current_line, raw[1:]))
            current_line += 1
        elif not raw.startswith("-"):
            current_line += 1
    return results


def _check_branch_rules(
    repo: Path,
    *,
    allow_default_branch: bool = False,
    strict_default: bool = True,
    branch_override: str | None = None,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if branch_override:
        branch = branch_override.strip()
    else:
        proc = git_run(repo, "rev-parse", "--abbrev-ref", "HEAD")
        if proc.returncode != 0:
            return [
                make_finding(
                    "git.root-boundary",
                    "error",
                    "Unable to determine current Git branch.",
                    "Run from a valid Git repository checkout with an initialized HEAD.",
                )
            ]
        branch = proc.stdout.strip()
    env_allow = os.environ.get("WS_ALLOW_DEFAULT_BRANCH") == "1"
    if branch in DEFAULT_BRANCHES:
        if strict_default and not (allow_default_branch or env_allow):
            findings.append(
                make_finding(
                    "branch.default-protection",
                    "error",
                    f"Direct commits or PR operations on default branch '{branch}' are blocked.",
                    "Create a feature branch off origin/main (e.g., git checkout -b feat/short-name origin/main) or pass --allow-default-branch if explicitly authorized.",
                )
            )
        return findings
    if branch != "HEAD" and not BRANCH_NAME_RE.fullmatch(branch):
        findings.append(
            make_finding(
                "branch.naming",
                "error",
                f"Branch name '{branch}' does not follow '<type>/<kebab-slug>' convention.",
                "Rename the branch using a Conventional Commit prefix (feat/, fix/, refactor/, docs/, chore/, test/, ci/) and lowercase kebab-case.",
            )
        )
    return findings


def check_staged(
    repo: Path, *, allow_default_branch: bool = False
) -> list[dict[str, Any]]:
    """Validate staged candidate changes before committing."""
    findings: list[dict[str, Any]] = []
    top = git_run(repo, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != repo.resolve():
        findings.append(
            make_finding(
                "git.root-boundary",
                "error",
                f"Active Git root does not match target repository {repo}.",
                "Run from the intended repository root and confirm nested Git boundaries.",
            )
        )
        return findings

    findings.extend(
        _check_branch_rules(
            repo, allow_default_branch=allow_default_branch, strict_default=True
        )
    )

    # Check whitespace & conflict markers via git diff --cached --check.
    ws_check = git_run(repo, "diff", "--cached", "--check")
    if ws_check.returncode != 0 and ws_check.stdout.strip():
        first_line = ws_check.stdout.strip().splitlines()[0]
        findings.append(
            make_finding(
                "git.whitespace-check",
                "error",
                f"Staged diff failed git diff --cached --check: {first_line}",
                "Fix trailing whitespace or unresolved conflict markers in staged files.",
            )
        )

    # Inspect staged entries for submodules/gitlinks and private/secret paths.
    raw_proc = git_run(repo, "diff", "--cached", "--raw", "--no-renames")
    if raw_proc.returncode == 0:
        for entry in raw_proc.stdout.splitlines():
            if not entry.startswith(":"):
                continue
            meta_part, _, path_part = entry.partition("\t")
            cols = meta_part[1:].split()
            if len(cols) < 5:
                continue
            new_mode, status = cols[1], cols[4]
            rel_path = path_part.strip().replace("\\", "/")
            if status == "D":
                continue
            if new_mode == "160000" or "/.git/" in f"/{rel_path}/":
                findings.append(
                    make_finding(
                        "git.nested-repo",
                        "error",
                        f"Staged nested Git repository or submodule detected: {rel_path}",
                        "Unstage the nested repository/submodule and keep clones isolated under ignored repo/.",
                        path=rel_path,
                    )
                )
            if _is_private_or_secret_path(rel_path):
                findings.append(
                    make_finding(
                        "git.private-tracked",
                        "error",
                        f"Refusing to stage private, ignored, or credential file: {rel_path}",
                        f"Unstage with `git reset HEAD -- {rel_path}` and keep local/secret files out of Git.",
                        path=rel_path,
                    )
                )

    # Check staged numstat for large deletions and unexpected binary additions.
    numstat = git_run(repo, "diff", "--cached", "--numstat")
    if numstat.returncode == 0:
        for row in numstat.stdout.splitlines():
            parts = row.split("\t", 2)
            if len(parts) != 3:
                continue
            added_s, deleted_s, rel_path = (
                parts[0],
                parts[1],
                parts[2].replace("\\", "/"),
            )
            if added_s == "-" and deleted_s == "-":
                if Path(rel_path).suffix.lower() not in BINARY_ASSET_EXTS:
                    findings.append(
                        make_finding(
                            "git.binary-addition",
                            "warning",
                            f"Staged binary file outside standard image assets: {rel_path}",
                            "Confirm this binary belongs in Git rather than build output or release assets.",
                            path=rel_path,
                        )
                    )
            elif deleted_s.isdigit() and int(deleted_s) >= LARGE_DELETION_THRESHOLD:
                findings.append(
                    make_finding(
                        "git.large-deletion",
                        "warning",
                        f"Large staged deletion ({deleted_s} lines) in {rel_path}.",
                        "Confirm the deletion is intentional before committing.",
                        path=rel_path,
                    )
                )

    # Scan staged added lines for conflict markers, credentials, and personal paths.
    diff_proc = git_run(repo, "diff", "--cached", "--unified=0", "--no-color")
    if diff_proc.returncode == 0:
        for rel_path, lineno, text in _parse_added_diff_lines(diff_proc.stdout):
            if CONFLICT_MARKER_RE.match(text):
                findings.append(
                    make_finding(
                        "git.conflict-markers",
                        "error",
                        "Unresolved merge conflict marker in staged content.",
                        "Resolve the merge conflict completely before committing.",
                        path=rel_path,
                        line=lineno,
                    )
                )
            if "guard:ignore-secret" not in text:
                for label, pattern in SECRET_PATTERNS:
                    if pattern.search(text):
                        findings.append(
                            make_finding(
                                "security.credentials",
                                "error",
                                f"Potential credential detected ({label}) in staged diff.",
                                "Remove the secret, rotate it if real, and store credentials in a secret manager.",
                                path=rel_path,
                                line=lineno,
                            )
                        )
            if _is_shared_doc_or_config(rel_path):
                hit = find_personal_path(text)
                if hit:
                    findings.append(
                        make_finding(
                            "security.personal-paths",
                            "error",
                            f"Personal absolute path '{hit}' in shared workspace file.",
                            "Replace with a relative path, $HOME, ~, or a placeholder like <user>.",
                            path=rel_path,
                            line=lineno,
                        )
                    )
    return findings


def check_repo_security(root: Path) -> list[dict[str, Any]]:
    """Repository-wide offline security, Git boundary and Actions hardening checks."""
    findings: list[dict[str, Any]] = []
    if (root / ".git").exists():
        # Check tracked files for private/secret files and symlinks escaping root.
        ls_proc = git_run(root, "ls-files", "-s")
        if ls_proc.returncode == 0:
            resolved_root = root.resolve()
            for row in ls_proc.stdout.splitlines():
                meta, _, rel_raw = row.partition("\t")
                cols = meta.split()
                if not cols or not rel_raw:
                    continue
                mode = cols[0]
                rel = rel_raw.strip().replace("\\", "/")
                if mode == "160000":
                    findings.append(
                        make_finding(
                            "git.nested-repo",
                            "error",
                            f"Tracked submodule/gitlink found in workspace: {rel}",
                            "Remove nested repository/submodule tracking; keep clones in ignored repo/.",
                            path=rel,
                        )
                    )
                if _is_private_or_secret_path(rel):
                    findings.append(
                        make_finding(
                            "git.private-tracked",
                            "error",
                            f"Tracked private or credential file in workspace: {rel}",
                            f"Untrack with `git rm --cached -- {rel}` and ensure it is ignored.",
                            path=rel,
                        )
                    )
                target = root / rel
                if mode == "120000" or target.is_symlink():
                    try:
                        resolved = target.resolve()
                    except OSError:
                        resolved = None
                    if resolved is None or not resolved.is_relative_to(resolved_root):
                        findings.append(
                            make_finding(
                                "security.symlink-escape",
                                "error",
                                f"Tracked symlink resolves outside workspace root: {rel}",
                                "Replace with a regular file or an in-workspace relative link.",
                                path=rel,
                            )
                        )

    # Check shared workspace docs/workflows/skills/config for personal absolute paths.
    for rel_root in (".agents", ".claude", ".opencode", "workflows", "docs", "config"):
        base = root / rel_root
        if not base.is_dir():
            continue
        for file_path in sorted(base.rglob("*")):
            if not file_path.is_file() or file_path.suffix.lower() not in {
                ".md",
                ".json",
                ".yaml",
                ".yml",
                ".txt",
            }:
                continue
            rel = file_path.relative_to(root).as_posix()
            for lineno, line in enumerate(
                file_path.read_text(encoding="utf8", errors="replace").splitlines(), 1
            ):
                hit = find_personal_path(line)
                if hit:
                    findings.append(
                        make_finding(
                            "security.personal-paths",
                            "error",
                            f"Personal absolute path '{hit}' in shared workspace file.",
                            "Use a relative path, $HOME, ~, or a generic placeholder.",
                            path=rel,
                            line=lineno,
                        )
                    )

    # Check GitHub Actions workflows for SHA pinning and minimal permissions.
    wf_dir = root / ".github/workflows"
    if wf_dir.is_dir():
        for wf in sorted(wf_dir.glob("*.y*ml")):
            rel = wf.relative_to(root).as_posix()
            text = wf.read_text(encoding="utf8")
            lines = text.splitlines()
            if not re.search(r"^permissions:", text, re.MULTILINE):
                findings.append(
                    make_finding(
                        "security.actions-permissions",
                        "error",
                        "GitHub Actions workflow does not declare explicit top-level permissions.",
                        "Add a minimal top-level `permissions:` block (for example `contents: read`).",
                        path=rel,
                    )
                )
            elif re.search(r"^permissions:\s*write-all\b", text, re.MULTILINE):
                findings.append(
                    make_finding(
                        "security.actions-permissions",
                        "error",
                        "GitHub Actions workflow grants broad `write-all` permissions.",
                        "Restrict `permissions:` to the minimal required scopes.",
                        path=rel,
                    )
                )
            for lineno, line in enumerate(lines, 1):
                match = ACTION_USES_RE.match(line)
                if not match:
                    continue
                ref = match.group(1).strip("'\"")
                if ref.startswith(("./", "docker://")):
                    continue
                if not ACTION_SHA_PIN_RE.search(ref):
                    findings.append(
                        make_finding(
                            "security.actions-pinning",
                            "error",
                            f"GitHub Action '{ref}' is not pinned to a 40-character commit SHA.",
                            "Pin `uses:` to an immutable 40-char commit SHA with a version comment.",
                            path=rel,
                            line=lineno,
                        )
                    )
    return findings


def validate_commit_subject(subject: str) -> list[tuple[str, str, str]]:
    """Return list of (severity, rule, message) issues for a commit/PR subject."""
    issues: list[tuple[str, str, str]] = []
    clean = subject.strip()
    if not clean:
        return [("error", "pr.commit-format", "Subject is empty.")]
    if len(clean) > 72:
        issues.append(
            (
                "error",
                "pr.commit-format",
                f"Subject exceeds 72 characters ({len(clean)} chars): {clean!r}",
            )
        )
    if clean.endswith("."):
        issues.append(
            (
                "error",
                "pr.commit-format",
                f"Subject must not end with a trailing period: {clean!r}",
            )
        )
    if not CONVENTIONAL_SUBJECT_RE.fullmatch(clean):
        issues.append(
            (
                "error",
                "pr.commit-format",
                f"Subject does not follow Conventional Commits ('<type>(<scope>): <imperative>'): {clean!r}",
            )
        )
    if EPHEMERAL_TASK_ID_RE.search(clean):
        issues.append(
            (
                "warning",
                "pr.ephemeral-task-id",
                f"Subject references ephemeral workspace task ID: {clean!r}",
            )
        )
    return issues


def validate_pr_body(body: str, changed_files: list[str]) -> list[dict[str, Any]]:
    """Validate PR body against PREF-004 (trivial vs. non-trivial 1-screen PR Brief)."""
    findings: list[dict[str, Any]] = []
    non_trivial = should_generate_brief(changed_files)
    normalized = body.replace("\r\n", "\n")
    if non_trivial:
        required_sections = (
            ("## PR Brief", "PR Brief heading (`## PR Brief — <title>`)"),
            ("### What changed & why", "`### What changed & why` section"),
            ("### Review order by risk", "`### Review order by risk` section"),
            ("### Verification", "`### Verification` section"),
        )
        for marker, label in required_sections:
            if marker not in normalized:
                findings.append(
                    make_finding(
                        "pr.body-format",
                        "error",
                        f"Non-trivial PR ({len(changed_files)} file(s)) is missing {label}.",
                        "Use the 1-screen PR Brief template from knowledge/preferences/PREF-004-pull-requests.md (or run `ws brief`).",
                    )
                )
    else:
        has_summary = "## Summary" in normalized or "## PR Brief" in normalized
        has_verify = "## Verification" in normalized or "### Verification" in normalized
        if not has_summary:
            findings.append(
                make_finding(
                    "pr.body-format",
                    "error",
                    "PR body is missing a `## Summary` (or `## PR Brief`) section.",
                    "Follow knowledge/preferences/PREF-004-pull-requests.md.",
                )
            )
        if not has_verify:
            findings.append(
                make_finding(
                    "pr.body-format",
                    "error",
                    "PR body is missing a `## Verification` section.",
                    "Record actual verification commands and outcomes per PREF-004.",
                )
            )
    return findings


def check_branch_and_pr(
    repo: Path,
    *,
    base_ref: str = "origin/main",
    pr_title: str | None = None,
    pr_body: str | None = None,
    allow_default_branch: bool = False,
    branch_override: str | None = None,
) -> list[dict[str, Any]]:
    """Enforce branch naming, default-branch protection, commit format and PR Brief rules."""
    findings = _check_branch_rules(
        repo,
        allow_default_branch=allow_default_branch,
        strict_default=True,
        branch_override=branch_override,
    )

    changed_files: list[str] = []
    if (repo / ".git").exists():
        base_ok = git_run(repo, "rev-parse", "--verify", base_ref).returncode == 0
        if base_ok:
            diff_names = git_run(repo, "diff", "--name-only", f"{base_ref}...HEAD")
            if diff_names.returncode == 0:
                changed_files = [
                    line.strip().replace("\\", "/")
                    for line in diff_names.stdout.splitlines()
                    if line.strip()
                ]
            log_proc = git_run(repo, "log", "--format=%h%x09%s", f"{base_ref}..HEAD")
            if log_proc.returncode == 0:
                for row in log_proc.stdout.splitlines():
                    if "\t" not in row:
                        continue
                    sha, subject = row.split("\t", 1)
                    if subject.startswith("Merge "):
                        continue
                    for _sev, rule, msg in validate_commit_subject(subject):
                        findings.append(
                            make_finding(
                                rule,
                                "warning",
                                f"Commit {sha}: {msg}",
                                "Use lightweight Conventional Commits (<= 72 chars) per PREF-005, or curate the squash PR title.",
                            )
                        )

    if pr_title is not None:
        for sev, rule, msg in validate_commit_subject(pr_title):
            mapped = "pr.title-format" if rule == "pr.commit-format" else rule
            findings.append(
                make_finding(
                    mapped,
                    sev,
                    f"PR title: {msg}",
                    "Use a concise, imperative Conventional Commit PR title (<= 72 chars) per PREF-004.",
                )
            )

    if pr_body is not None:
        findings.extend(validate_pr_body(pr_body, changed_files))

    return findings


def check_clean_working_tree(repo: Path) -> list[dict[str, Any]]:
    """Block pre-merge readiness when uncommitted changes exist outside scratch/."""
    findings: list[dict[str, Any]] = []
    if not (repo / ".git").exists():
        return findings
    proc = git_run(repo, "status", "--porcelain=v1", "-uall")
    if proc.returncode != 0:
        return findings
    dirty = [
        line[3:].strip().replace("\\", "/")
        for line in proc.stdout.splitlines()
        if line.strip()
        and not line[3:].strip().replace("\\", "/").startswith("scratch/")
    ]
    if dirty:
        preview = ", ".join(dirty[:5])
        suffix = f" (+{len(dirty) - 5} more)" if len(dirty) > 5 else ""
        findings.append(
            make_finding(
                "git.dirty-tree",
                "error",
                f"Working tree has uncommitted changes: {preview}{suffix}.",
                "Commit, stash, or discard local changes and re-run verification before merging.",
                path=dirty[0],
            )
        )
    return findings


def _matches_protected(rel_posix: str, protected_paths: list[str]) -> bool:
    norm = normalize_rel_path(rel_posix)
    return any(
        norm == entry or (entry.endswith("/") and norm.startswith(entry))
        for entry in protected_paths
    )


def check_protected_policy(
    root: Path, *, base_ref: str, protected_paths: list[str]
) -> list[dict[str, Any]]:
    """Compare candidate changes against base_ref to prevent silently weakening guardrails."""
    findings: list[dict[str, Any]] = []
    if not (root / ".git").exists():
        return findings
    if git_run(root, "rev-parse", "--verify", base_ref).returncode != 0:
        return [
            make_finding(
                "policy.base-unavailable",
                "warning",
                f"Cannot compare protected policies: base ref '{base_ref}' not found locally.",
                f"Fetch '{base_ref}' (e.g. git fetch origin) or pass an existing --base ref.",
            )
        ]

    changed: set[str] = set()
    for args in (
        ("diff", "--name-only", f"{base_ref}...HEAD"),
        ("diff", "--name-only", "--cached"),
        ("diff", "--name-only"),
    ):
        proc = git_run(root, *args)
        if proc.returncode == 0:
            changed.update(
                line.strip().replace("\\", "/")
                for line in proc.stdout.splitlines()
                if line.strip()
            )

    touched_protected = sorted(
        p for p in changed if _matches_protected(p, protected_paths)
    )
    if not touched_protected:
        return findings

    findings.append(
        make_finding(
            "policy.protected-change",
            "warning",
            f"Protected policy file(s) modified vs {base_ref}: {', '.join(touched_protected)}",
            "Ensure reviewer explicitly approves policy/guardrail changes and accompanying regression tests.",
        )
    )

    # 1. Prevent silent removal or shrinking of required checks in config/checks.json.
    if "config/checks.json" in changed:
        old_raw = git_run(root, "show", f"{base_ref}:config/checks.json")
        if old_raw.returncode == 0 and (root / "config/checks.json").is_file():
            try:
                old_projects = json.loads(old_raw.stdout).get("projects", {})
                new_projects = json.loads(
                    (root / "config/checks.json").read_text(encoding="utf8")
                ).get("projects", {})
            except (json.JSONDecodeError, AttributeError):
                old_projects, new_projects = {}, {}
            for proj, old_spec in old_projects.items():
                if proj not in new_projects:
                    findings.append(
                        make_finding(
                            "policy.checks-weakened",
                            "error",
                            f"Project '{proj}' was removed from config/checks.json compared to {base_ref}.",
                            "Restore the project's required checks or document explicit approval.",
                            path="config/checks.json",
                        )
                    )
                    continue
                new_spec = new_projects[proj]
                for action in ("lint", "types", "test"):
                    old_cmds = old_spec.get(action, [])
                    new_cmds = new_spec.get(action, [])
                    if isinstance(old_cmds, list) and (
                        not isinstance(new_cmds, list) or len(new_cmds) < len(old_cmds)
                    ):
                        findings.append(
                            make_finding(
                                "policy.checks-weakened",
                                "error",
                                f"Checks suite {proj}.{action} shrunk from {len(old_cmds)} to {len(new_cmds) if isinstance(new_cmds, list) else 0} command(s).",
                                "Do not remove required verification commands without explicit owner approval.",
                                path="config/checks.json",
                            )
                        )

    # 2. Detect newly added blanket lint/type suppressions in scripts/ or tests/.
    diff_scripts = git_run(
        root, "diff", "--unified=0", "--no-color", base_ref, "--", "scripts", "tests"
    )
    if diff_scripts.returncode == 0:
        for rel_path, lineno, text in _parse_added_diff_lines(diff_scripts.stdout):
            if "guard:ignore-suppression" in text:
                continue
            if BLANKET_SUPPRESSION_RE.search(text):
                findings.append(
                    make_finding(
                        "policy.lint-suppression",
                        "error",
                        "Blanket lint or type suppression added without an explicit rule/error code.",
                        "Fix the underlying issue or specify an explicit rule code (e.g. `# noqa: CODE` / `# type: ignore[code]`).",
                        path=rel_path,
                        line=lineno,
                    )
                )

    # 3. Detect removed *_contract(...) calls in tests/integration/verify.py.
    if "tests/integration/verify.py" in changed:
        old_v = git_run(root, "show", f"{base_ref}:tests/integration/verify.py")
        if old_v.returncode == 0 and (root / "tests/integration/verify.py").is_file():
            new_v = (root / "tests/integration/verify.py").read_text(encoding="utf8")
            old_calls = set(re.findall(r"\b([a-z0-9_]+_contract)\b", old_v.stdout))
            new_calls = set(re.findall(r"\b([a-z0-9_]+_contract)\b", new_v))
            removed = sorted(old_calls - new_calls)
            for name in removed:
                findings.append(
                    make_finding(
                        "policy.tests-disabled",
                        "error",
                        f"Integration contract '{name}' was removed from tests/integration/verify.py.",
                        "Keep all contract suites registered and active in tests/integration/verify.py.",
                        path="tests/integration/verify.py",
                    )
                )

    # 4. Warn if enforcement scripts changed without any test changes.
    enforcement_changed = [
        p for p in touched_protected if p.startswith("scripts/") and p.endswith(".py")
    ]
    tests_changed = [p for p in changed if p.startswith("tests/")]
    if enforcement_changed and not tests_changed:
        findings.append(
            make_finding(
                "policy.missing-regression-test",
                "warning",
                f"Enforcement script(s) changed without test updates: {', '.join(enforcement_changed)}",
                "Add or update regression tests under tests/integration/ for guardrail changes.",
            )
        )

    return findings
