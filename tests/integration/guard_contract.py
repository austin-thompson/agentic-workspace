"""Regression tests for ws guard (staged, branch/PR, security, policy, docs, budgets, hooks)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from workspace_day import check, invoke

AUTHOR = ("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid")


def _git(
    cwd: Path, *args: str, check_ok: bool = True
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf8",
        check=False,
    )
    if check_ok and proc.returncode != 0:
        raise AssertionError(f"git {args} failed: {proc.stdout}{proc.stderr}")
    return proc


def _clone_workspace(src: Path, dst: Path) -> None:
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "repo", "scratch", "worktrees", "private", ".venv"
        ),
    )


def _init_git_repo(repo: Path, branch: str = "main") -> None:
    _git(repo, "init", "-q", "-b", branch)
    _git(repo, "add", ".")
    _git(repo, *AUTHOR, "commit", "-qm", "chore: seed fixture")
    _git(repo, "update-ref", f"refs/remotes/origin/{branch}", "HEAD")


def guard_contract(root: Path, env: dict[str, str], snapshot) -> None:
    # 1. Default ws guard passes and is strictly read-only on a valid workspace.
    before = snapshot(root)
    payload = json.loads(invoke(root, env, "--json", "guard"))
    check(
        payload["schema"] == 1 and payload["ok"] is True, f"ws guard failed: {payload}"
    )
    data = payload["data"]
    check(data["errors"] == 0, f"unexpected guard errors: {data['findings']}")
    check(
        {
            "skills.registration",
            "checks.integrity",
            "tests.registration",
            "security.repository",
            "docs.integrity",
            "context.budgets",
        }
        <= set(data["passed"]),
        f"missing expected guard groups: {data['passed']}",
    )
    check(snapshot(root) == before, "ws guard mutated workspace files")

    with tempfile.TemporaryDirectory(prefix="ws-guard-") as tmp_dir:
        tmp = Path(tmp_dir).resolve()

        # 2. Staged checks: default branch blocked, bad branch name blocked, secrets/conflicts/private files blocked.
        case_staged = tmp / "staged"
        _clone_workspace(root, case_staged)
        _init_git_repo(case_staged, branch="main")
        (case_staged / "README.md").write_text(
            (case_staged / "README.md").read_text(encoding="utf8") + "\nNote.\n",
            encoding="utf8",
        )
        _git(case_staged, "add", "README.md")
        blocked_main = json.loads(
            invoke(case_staged, env, "--json", "guard", "--staged", code=1)
        )["data"]
        check(
            any(
                f["rule"] == "branch.default-protection"
                for f in blocked_main["findings"]
            ),
            f"expected default branch block: {blocked_main}",
        )
        allowed_main = json.loads(
            invoke(
                case_staged,
                env,
                "--json",
                "guard",
                "--staged",
                "--allow-default-branch",
            )
        )["data"]
        check(
            allowed_main["ok"] is True, f"allow-default-branch failed: {allowed_main}"
        )

        # Bad branch name is rejected.
        _git(case_staged, "checkout", "-q", "-b", "random_branch_name")
        bad_branch = json.loads(
            invoke(case_staged, env, "--json", "guard", "--staged", code=1)
        )["data"]
        check(
            any(f["rule"] == "branch.naming" for f in bad_branch["findings"]),
            f"expected branch naming block: {bad_branch}",
        )

        # Valid feature branch with staged secret, conflict marker, private file, and personal path.
        _git(case_staged, "checkout", "-q", "-b", "feat/guard-check")
        secret_tok = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2"
        (case_staged / "docs/leak.md").write_text(
            f"# Leak\n\nToken: {secret_tok}\nPath: C:/Users/alice/secret.txt\n"
            "<<<<<<< HEAD\na\n=======\nb\n>>>>>>> branch\n",
            encoding="utf8",
        )
        (case_staged / ".env").write_text("SECRET=1\n", encoding="utf8")
        _git(case_staged, "add", "-f", "docs/leak.md", ".env")
        staged_bad = json.loads(
            invoke(case_staged, env, "--json", "guard", "--staged", code=1)
        )["data"]
        bad_rules = {f["rule"] for f in staged_bad["findings"]}
        check(
            {
                "security.credentials",
                "security.personal-paths",
                "git.conflict-markers",
                "git.private-tracked",
            }
            <= bad_rules,
            f"missing staged guardrail rules: {bad_rules}",
        )

        # 3. Branch & PR rules + Protected-policy self-guard (--pr --base origin/main).
        case_pr = tmp / "pr-rules"
        _clone_workspace(root, case_pr)
        _init_git_repo(case_pr, branch="main")
        _git(case_pr, "checkout", "-q", "-b", "feat/pr-validation")
        # Bad commit subject + weakened checks.json + blanket suppression + removed contract in verify.py.
        checks_path = case_pr / "config/checks.json"
        checks_data = json.loads(checks_path.read_text(encoding="utf8"))
        checks_data["projects"]["."]["lint"] = checks_data["projects"]["."]["lint"][:1]
        checks_path.write_text(
            json.dumps(checks_data, indent=2) + "\n", encoding="utf8"
        )
        (case_pr / "scripts/tmp_probe.py").write_text(
            "x = 1  # " + "noqa\n", encoding="utf8"
        )
        verify_path = case_pr / "tests/integration/verify.py"
        verify_path.write_text(
            verify_path.read_text(encoding="utf8").replace(
                "skills_contract", "removed_call"
            ),
            encoding="utf8",
        )
        _git(
            case_pr,
            "add",
            "config/checks.json",
            "scripts/tmp_probe.py",
            "tests/integration/verify.py",
        )
        _git(case_pr, *AUTHOR, "commit", "-qm", "Bad non-conventional commit.")

        bad_body = case_pr / "pr_body.md"
        bad_body.write_text("Just a quick change\n", encoding="utf8")
        pr_bad = json.loads(
            invoke(
                case_pr,
                env,
                "--json",
                "guard",
                "--pr",
                "--base",
                "origin/main",
                "--pr-title",
                "Bad PR title.",
                "--pr-body",
                str(bad_body),
                code=1,
            )
        )["data"]
        pr_rules = {f["rule"] for f in pr_bad["findings"]}
        check(
            {
                "pr.commit-format",
                "pr.title-format",
                "pr.body-format",
                "policy.checks-weakened",
                "policy.lint-suppression",
                "policy.tests-disabled",
            }
            <= pr_rules,
            f"missing PR/policy guardrail rules: {pr_rules}",
        )

        # Valid trivial PR body on a clean Conventional Commit branch passes --pr.
        case_pr_ok = tmp / "pr-ok"
        _clone_workspace(root, case_pr_ok)
        _init_git_repo(case_pr_ok, branch="main")
        _git(case_pr_ok, "checkout", "-q", "-b", "docs/add-note")
        (case_pr_ok / "README.md").write_text(
            (case_pr_ok / "README.md").read_text(encoding="utf8") + "\n",
            encoding="utf8",
        )
        _git(case_pr_ok, "add", "README.md")
        _git(case_pr_ok, *AUTHOR, "commit", "-qm", "docs: add clarifying newline")
        good_body = case_pr_ok / "pr_ok.md"
        good_body.write_text(
            "## Summary\n- Note.\n\n## Verification\n- `ws guard` - passed\n",
            encoding="utf8",
        )
        pr_ok = json.loads(
            invoke(
                case_pr_ok,
                env,
                "--json",
                "guard",
                "--pr",
                "--base",
                "origin/main",
                "--pr-title",
                "docs: add clarifying newline",
                "--pr-body",
                str(good_body),
            )
        )["data"]
        check(pr_ok["ok"] is True, f"expected valid PR to pass: {pr_ok}")

        # 4. Docs, unregistered test module, Actions pinning, and context budget guards.
        case_docs = tmp / "docs-and-budgets"
        _clone_workspace(root, case_docs)
        _init_git_repo(case_docs, branch="main")
        # Unregistered integration test module.
        (case_docs / "tests/integration/orphan_contract.py").write_text(
            "def orphan(): pass\n", encoding="utf8"
        )
        # Broken link, broken anchor, unknown ws command, unknown slash command, overdue Review by.
        (case_docs / "docs/bad_doc.md").write_text(
            "# Bad\n\nReview by: 2020-01-01\n\n"
            "See [missing](no-such-file.md) and [bad anchor](commands.md#no-such-heading).\n"
            "Run `ws nonexistent-cmd` and `/unknown-slash`.\n",
            encoding="utf8",
        )
        # Unindexed knowledge file & duplicate ID.
        (case_docs / "knowledge/lessons/LES-001-dup.md").write_text(
            "# Dup\n", encoding="utf8"
        )
        # Broken CLAUDE.md import.
        (case_docs / "CLAUDE.md").write_text("broken\n", encoding="utf8")
        # Orphaned handoff.
        (case_docs / "tasks/P9-999-handoff.md").write_text(
            "# Orphan handoff\n", encoding="utf8"
        )
        # Bloated adapter body + over-budget AGENTS.md.
        (case_docs / ".opencode/skills/autopsy/SKILL.md").write_text(
            (case_docs / ".opencode/skills/autopsy/SKILL.md").read_text(encoding="utf8")
            + ("x" * 600),
            encoding="utf8",
        )
        (case_docs / "AGENTS.md").write_text(
            (case_docs / "AGENTS.md").read_text(encoding="utf8") + ("a" * 3500),
            encoding="utf8",
        )
        # Unpinned action & missing permissions in workflow.
        (case_docs / ".github/workflows/ci.yml").write_text(
            "name: Bad\non: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n"
            "    steps:\n      - uses: actions/checkout@v4\n",
            encoding="utf8",
        )
        docs_bad = json.loads(invoke(case_docs, env, "--json", "guard", code=1))["data"]
        doc_rules = {f["rule"] for f in docs_bad["findings"]}
        check(
            {
                "tests.unregistered-module",
                "docs.broken-link",
                "docs.broken-anchor",
                "docs.unknown-ws-command",
                "docs.unknown-slash-command",
                "docs.duplicate-id",
                "docs.unindexed-knowledge",
                "docs.client-imports",
                "docs.orphaned-handoff",
                "docs.overdue-review",
                "context.startup-budget",
                "context.duplicate-adapter-body",
                "security.actions-pinning",
                "security.actions-permissions",
            }
            <= doc_rules,
            f"missing docs/budget/actions rules: {doc_rules}",
        )

        # 5. Repository-local hook installation via bootstrap.py --install-hooks.
        case_hooks = tmp / "hooks"
        _clone_workspace(root, case_hooks)
        _init_git_repo(case_hooks, branch="main")
        proc_boot = subprocess.run(
            [sys.executable, "-B", "scripts/bootstrap.py", "--install-hooks"],
            cwd=case_hooks,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        check(
            proc_boot.returncode == 0,
            f"bootstrap --install-hooks failed: {proc_boot.stderr}",
        )
        hooks_path = _git(
            case_hooks, "config", "--local", "--get", "core.hooksPath"
        ).stdout.strip()
        check(
            hooks_path == ".githooks",
            f"expected core.hooksPath=.githooks, got {hooks_path!r}",
        )

        # 6. Pre-merge readiness guard (`ws guard --merge`) enforces clean tree,
        # fresh verification receipts on exact HEAD, and emits 40-char merge command.
        case_merge = tmp / "merge"
        _clone_workspace(root, case_merge)
        _init_git_repo(case_merge, branch="main")
        _git(case_merge, "checkout", "-b", "feat/merge-gate-demo")
        (case_merge / "README.md").write_text(
            (case_merge / "README.md").read_text(encoding="utf8") + "\n",
            encoding="utf8",
        )
        # Dirty tree + missing verification receipt both block `--merge`.
        merge_dirty = json.loads(
            invoke(
                case_merge,
                env,
                "--json",
                "guard",
                "--merge",
                "--base",
                "main",
                code=1,
            )
        )["data"]
        dirty_rules = {f["rule"] for f in merge_dirty["findings"]}
        check(
            {"git.dirty-tree", "delivery.missing-verification"} <= dirty_rules,
            f"expected dirty-tree + missing-verification, got {dirty_rules}",
        )
        _git(case_merge, "add", "README.md")
        _git(
            case_merge,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            "commit",
            "-m",
            "docs: touch readme",
        )
        # Record fresh `check` receipt matching exact HEAD.
        sys.path.insert(0, str(case_merge / "scripts"))
        from lifecycle import record_verification_receipt

        record_verification_receipt(
            case_merge,
            repository=".",
            action="check",
            status="passed",
            code=0,
            executed_count=3,
        )
        merge_ok = json.loads(
            invoke(
                case_merge,
                env,
                "--json",
                "guard",
                "--merge",
                "--base",
                "main",
                code=0,
            )
        )["data"]
        expected_sha = _git(case_merge, "rev-parse", "HEAD").stdout.strip()
        check(
            merge_ok["ok"] and merge_ok.get("head_sha") == expected_sha,
            f"expected ok merge report with 40-char head_sha, got {merge_ok}",
        )
        check(
            f"--match-head-commit {expected_sha}" in merge_ok.get("merge_command", ""),
            f"missing full-SHA merge command: {merge_ok}",
        )

    print("PASS deterministic workspace guardrails, branch/PR rules, docs and hooks")
