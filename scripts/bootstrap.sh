#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
[[ -d .git && -f config/repos.yaml ]] || { echo "Expected workspace clone" >&2; exit 1; }
mkdir -p repo worktrees scratch private tasks research automations knowledge/{preferences,decisions,lessons,references}
echo "Local directories ready."
