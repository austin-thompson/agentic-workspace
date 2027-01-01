"""Deterministic workspace guardrail runner (`ws guard`)."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

from guard_docs import check_context_budgets, check_docs_integrity
from guard_git import (
    check_branch_and_pr,
    check_clean_working_tree,
    check_protected_policy,
    check_repo_security,
    check_staged,
    make_finding,
)
from lifecycle import check_verification_freshness, validate_task_delivery
from native import load_checks, validate_checks_config
from skills import validate_skills
from ws_io import git_run, require_safe_path, require_schema_v1

GUARD_CONFIG_PATH = Path("config/guard.json")
DEFAULT_BUDGETS = {
    "startup_chars_baseline": 7230,
    "startup_warn_pct": 10,
    "startup_max_chars": 9500,
    "skill_description_max_chars": 220,
    "total_descriptions_max_chars": 2200,
    "adapter_max_chars": 450,
}
DEFAULT_PROTECTED_PATHS = [
    "AGENTS.md",
    "knowledge/preferences/",
    "config/checks.json",
    "config/skills.json",
    "config/guard.json",
    ".github/workflows/",
    ".githooks/",
    "scripts/skills.py",
    "scripts/health_check.py",
    "scripts/native.py",
    "scripts/guard.py",
    "scripts/guard_git.py",
    "scripts/guard_docs.py",
    "tests/integration/verify.py",
]


def load_guard_config(root: Path) -> dict[str, Any]:
    path = root / GUARD_CONFIG_PATH
    if not path.is_file():
        return {
            "schema": 1,
            "context_budgets": dict(DEFAULT_BUDGETS),
            "protected_paths": list(DEFAULT_PROTECTED_PATHS),
        }
    require_safe_path(path, "Unsafe guard configuration")
    data = require_schema_v1(
        json.loads(path.read_text(encoding="utf8")),
        "Invalid guard config schema",
    )
    budgets = {**DEFAULT_BUDGETS, **(data.get("context_budgets") or {})}
    protected = list(data.get("protected_paths") or DEFAULT_PROTECTED_PATHS)
    return {"schema": 1, "context_budgets": budgets, "protected_paths": protected}


def check_skills_and_commands(root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for err in validate_skills(root):
        rule = (
            "commands.policy"
            if err.startswith(
                (
                    "Command ",
                    "Background command",
                    "Current-session command",
                    "Unregistered OpenCode command",
                    "Registered OpenCode command",
                )
            )
            else "skills.registry"
        )
        findings.append(
            make_finding(
                rule,
                "error",
                err,
                "Fix the skill registration, adapter, or command file and re-run `ws skills check`.",
                path="config/skills.json",
            )
        )
    return findings


def check_checks_integrity(root: Path) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    try:
        projects = load_checks(root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [
            make_finding(
                "checks.schema",
                "error",
                f"Failed to load config/checks.json: {exc}",
                "Repair config/checks.json to match schema version 1.",
                path="config/checks.json",
            )
        ]
    for err in validate_checks_config(projects):
        findings.append(
            make_finding(
                "checks.empty-suite"
                if "no commands" in err or "missing required" in err
                else "checks.schema",
                "error",
                err,
                "Define non-empty lint, types, and test commands for every project in config/checks.json.",
                path="config/checks.json",
            )
        )
    return findings


def _imported_stems(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf8", errors="replace"))
    except SyntaxError:
        return set()
    stems: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                stems.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            stems.add(node.module.split(".")[0])
    return stems


def check_unregistered_tests(root: Path) -> list[dict[str, Any]]:
    """Detect integration test modules under tests/integration/ never referenced by verify.py."""
    findings: list[dict[str, Any]] = []
    test_dir = root / "tests/integration"
    verify_path = test_dir / "verify.py"
    if not verify_path.is_file():
        return findings
    # Build reachability graph starting from verify.py via Python AST imports + direct subprocess refs.
    modules = {p.stem: p for p in sorted(test_dir.glob("*.py"))}
    referenced: set[str] = {"verify"}
    queue = ["verify"]
    while queue:
        current = queue.pop()
        path = modules[current]
        text = path.read_text(encoding="utf8", errors="replace")
        imported = _imported_stems(path)
        for candidate in modules:
            if candidate in referenced:
                continue
            if candidate in imported or (
                current == "verify" and f"{candidate}.py" in text
            ):
                referenced.add(candidate)
                queue.append(candidate)
    for stem in sorted(set(modules) - referenced):
        rel = modules[stem].relative_to(root).as_posix()
        findings.append(
            make_finding(
                "tests.unregistered-module",
                "error",
                f"Integration test module '{rel}' is not registered or executed by tests/integration/verify.py.",
                "Wire the module into tests/integration/verify.py or remove dead test code.",
                path=rel,
            )
        )
    return findings


def _run_group(
    group_name: str,
    group_findings: list[dict[str, Any]],
    passed: list[str],
    all_findings: list[dict[str, Any]],
) -> None:
    all_findings.extend(group_findings)
    if not any(f["severity"] == "error" for f in group_findings):
        passed.append(group_name)


def run_guard(
    root: Path,
    *,
    mode: str = "default",
    repo: Path | None = None,
    base_ref: str | None = None,
    task: str | None = None,
    pr_title: str | None = None,
    pr_body: str | None = None,
    allow_default_branch: bool = False,
    branch_override: str | None = None,
) -> dict[str, Any]:
    """Execute deterministic workspace guardrails and return a structured report."""
    target_repo = (repo or root).resolve()
    config = load_guard_config(root)
    passed: list[str] = []
    findings: list[dict[str, Any]] = []

    if mode == "staged":
        _run_group(
            "git.staged",
            check_staged(target_repo, allow_default_branch=allow_default_branch),
            passed,
            findings,
        )
        if base_ref and target_repo == root.resolve():
            _run_group(
                "policy.protected",
                check_protected_policy(
                    root,
                    base_ref=base_ref,
                    protected_paths=config["protected_paths"],
                ),
                passed,
                findings,
            )
    elif mode == "pr":
        effective_base = base_ref or "origin/main"
        _run_group(
            "branch.pr-rules",
            check_branch_and_pr(
                target_repo,
                base_ref=effective_base,
                pr_title=pr_title,
                pr_body=pr_body,
                allow_default_branch=allow_default_branch,
                branch_override=branch_override,
            ),
            passed,
            findings,
        )
        if target_repo == root.resolve():
            _run_group(
                "policy.protected",
                check_protected_policy(
                    root,
                    base_ref=effective_base,
                    protected_paths=config["protected_paths"],
                ),
                passed,
                findings,
            )
    elif mode in ("default", "delivery"):
        _run_group(
            "skills.registration", check_skills_and_commands(root), passed, findings
        )
        _run_group("checks.integrity", check_checks_integrity(root), passed, findings)
        _run_group(
            "tests.registration", check_unregistered_tests(root), passed, findings
        )
        _run_group("security.repository", check_repo_security(root), passed, findings)
        _run_group("docs.integrity", check_docs_integrity(root), passed, findings)
        _run_group(
            "context.budgets",
            check_context_budgets(root, config["context_budgets"]),
            passed,
            findings,
        )
        if base_ref:
            _run_group(
                "policy.protected",
                check_protected_policy(
                    root,
                    base_ref=base_ref,
                    protected_paths=config["protected_paths"],
                ),
                passed,
                findings,
            )
        if mode == "delivery":
            effective_base = base_ref or "origin/main"
            _run_group(
                "branch.pr-rules",
                check_branch_and_pr(
                    target_repo,
                    base_ref=effective_base,
                    pr_title=pr_title,
                    pr_body=pr_body,
                    allow_default_branch=allow_default_branch,
                ),
                passed,
                findings,
            )
            if task:
                _run_group(
                    "delivery.lifecycle",
                    validate_task_delivery(root, task),
                    passed,
                    findings,
                )
            else:
                rel_repo = (
                    "."
                    if target_repo == root.resolve()
                    else target_repo.relative_to(root.resolve()).as_posix()
                )
                _run_group(
                    "delivery.verification",
                    check_verification_freshness(root, repository=rel_repo),
                    passed,
                    findings,
                )
    elif mode == "merge":
        effective_base = base_ref or "origin/main"
        _run_group(
            "branch.pr-rules",
            check_branch_and_pr(
                target_repo,
                base_ref=effective_base,
                pr_title=pr_title,
                pr_body=pr_body,
                allow_default_branch=allow_default_branch,
                branch_override=branch_override,
            ),
            passed,
            findings,
        )
        _run_group(
            "git.clean",
            check_clean_working_tree(target_repo),
            passed,
            findings,
        )
        if target_repo == root.resolve():
            _run_group(
                "policy.protected",
                check_protected_policy(
                    root,
                    base_ref=effective_base,
                    protected_paths=config["protected_paths"],
                ),
                passed,
                findings,
            )
        rel_repo = (
            "."
            if target_repo == root.resolve()
            else target_repo.relative_to(root.resolve()).as_posix()
        )
        _run_group(
            "delivery.verification",
            check_verification_freshness(
                root,
                repository=rel_repo,
                required_actions=("lint", "types", "test"),
            ),
            passed,
            findings,
        )
        if task:
            _run_group(
                "delivery.lifecycle",
                validate_task_delivery(root, task),
                passed,
                findings,
            )
    else:
        raise ValueError(f"Unsupported guard mode: {mode!r}")

    error_count = sum(1 for item in findings if item["severity"] == "error")
    warn_count = sum(1 for item in findings if item["severity"] == "warning")
    report: dict[str, Any] = {
        "mode": mode,
        "ok": error_count == 0,
        "code": 0 if error_count == 0 else 1,
        "errors": error_count,
        "warnings": warn_count,
        "passed": passed,
        "findings": findings,
    }
    if mode == "merge" and (target_repo / ".git").exists():
        head_proc = git_run(target_repo, "rev-parse", "--verify", "HEAD")
        if head_proc.returncode == 0:
            head_sha = head_proc.stdout.strip()
            report["head_sha"] = head_sha
            report["merge_command"] = (
                f"gh pr merge <PR> --squash --match-head-commit {head_sha}"
            )
    return report


def format_guard_report(report: dict[str, Any]) -> str:
    """Render a crisp, human-readable summary of guardrail outcomes."""
    lines = [f"PASS  {group}" for group in report["passed"]]
    for item in report["findings"]:
        tag = "FAIL" if item["severity"] == "error" else "WARN"
        lines.append("")
        lines.append(f"{tag}  {item['rule']}")
        if item.get("path"):
            loc = (
                f"{item['path']}:{item['line']}"
                if item.get("line") is not None
                else item["path"]
            )
            lines.append(f"      {loc}")
        lines.append(f"      {item['message']}")
        if item.get("fix"):
            lines.append(f"      Fix: {item['fix']}")
    status = "OK" if report["ok"] else "BLOCKED"
    err_word = "error" if report["errors"] == 1 else "errors"
    warn_word = "warning" if report["warnings"] == 1 else "warnings"
    lines.append("")
    lines.append(
        f"Result: {status} - {report['errors']} {err_word}, {report['warnings']} {warn_word}"
    )
    if report.get("ok") and report.get("head_sha"):
        lines.append(f"Head:  {report['head_sha']}")
        lines.append(f"Merge: {report['merge_command']}")
    return "\n".join(lines)
