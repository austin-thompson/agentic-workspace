#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
export GIT_OPTIONAL_LOCKS=0 GIT_NO_LAZY_FETCH=1
fail() { echo "FAIL $*" >&2; exit 1; }
check_root() {
  [[ -d "$1/.git" ]] || fail "Missing standalone clone at $1"
  prefix=$(git -C "$1" rev-parse --show-prefix) || fail "$1 inaccessible"
  [[ -z "$prefix" ]] || fail "$1 is inside another repository"
  git -C "$1" rev-parse --verify HEAD >/dev/null || fail "$1 HEAD"
}
check_root .
for file in README.md AGENTS.md knowledge/index.md config/repos.yaml scripts/bootstrap.sh .agents/skills/{research,project-bootstrap,code-review,session-handoff,workspace-audit,deliver}/SKILL.md; do
  [[ -s "$file" ]] || fail "$file missing or empty"
done
for dir in tasks research automations workflows templates knowledge/{preferences,decisions,lessons,references} repo worktrees scratch private; do
  [[ -d "$dir" ]] || fail "Missing $dir"
done
for path in repo worktrees scratch private .env config/local.yaml; do
  git check-ignore -q "$path" || fail "$path exposed"
done
tracked=$(git ls-files -- repo worktrees scratch private .env config/local.yaml)
[[ -z "$tracked" ]] || fail "Local files already tracked"
# Read only the registry's documented three-field format.
mapfile -t rows < <(tr -d '\r' < config/repos.yaml)
[[ ${rows[0]-} == repositories: && ${#rows[@]} -gt 1 ]] || fail "Registry header or entries"
for ((i=1; i<${#rows[@]}; i+=3)); do
  [[ ${rows[i]} =~ ^"  - path: "(repo/[a-zA-Z0-9_][-a-zA-Z0-9._]*)$ ]] || fail "Registry path"
  project=${BASH_REMATCH[1]}
  [[ ${rows[i+1]-} =~ ^"    remote: "([a-zA-Z0-9_][-a-zA-Z0-9._]*)$ ]] || fail "Registry remote"
  remote=${BASH_REMATCH[1]}
  [[ ${rows[i+2]-} =~ ^"    default_branch: "([a-zA-Z0-9_][-a-zA-Z0-9._/]*)$ ]] || fail "Registry branch"
  branch=${BASH_REMATCH[1]}
  git check-ref-format "refs/remotes/$remote/$branch" || fail "Invalid tracking ref"
  check_root "$project"
  git -C "$project" remote get-url "$remote" >/dev/null || fail "$project remote"
  git -C "$project" show-ref --verify --quiet "refs/remotes/$remote/$branch" || fail "$project missing $remote/$branch"
  echo "OK $project ($remote/$branch)"
done
echo "OK workspace layout and Git boundaries"
