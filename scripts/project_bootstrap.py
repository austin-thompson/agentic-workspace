"""Create a standalone starter only when explicitly requested at a Git root."""

import argparse
import subprocess
from pathlib import Path

HEADER = """#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
"""
PROFILES = {
    "python": """case "$(uname -s)" in
  MINGW*|MSYS*) py=python ;;
  *) py=python3 ;;
esac
"$py" -B - <<'PY'
import unittest
suite = unittest.defaultTestLoader.discover(".")
if not suite.countTestCases():
    raise SystemExit("No tests discovered")
raise SystemExit(not unittest.TextTestRunner().run(suite).wasSuccessful())
PY
""",
    "go": """go vet ./...
go build ./...
go test ./...
""",
    "rust": """cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
""",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("profile", choices=PROFILES)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not (root / ".git").is_dir() or root == Path(__file__).resolve().parents[1]:
        parser.error("Expected a separate standalone Git root")
    actual = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=root, text=True
    )
    if Path(actual.strip()).resolve() != root:
        parser.error("Wrong Git root")
    current = subprocess.run(
        ["git", "config", "--local", "--get", "fetch.prune"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if current.returncode != 0 or current.stdout.strip().lower() != "true":
        subprocess.run(
            ["git", "config", "--local", "fetch.prune", "true"],
            cwd=root,
            check=True,
        )
    target = root / "verify.sh"
    if target.is_symlink():
        parser.error("Refusing linked verify.sh")
    text = HEADER + PROFILES[args.profile]
    try:
        with target.open("x", encoding="utf8", newline="\n") as out:
            out.write(text)
    except FileExistsError:
        if not target.is_file() or target.read_bytes() != text.encode():
            parser.error("Existing verify.sh preserved. Review the local version.")
        print("Starter unchanged")
    else:
        print("Created verify.sh. Review before running with Bash.")


if __name__ == "__main__":
    main()
