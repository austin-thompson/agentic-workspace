#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export GIT_OPTIONAL_LOCKS=0 GIT_NO_LAZY_FETCH=1
case "$(uname -s)" in
  MINGW*|MSYS*) python_cmd=python; export WORKSPACE_BASH="$(cygpath -w "$BASH")" ;;
  *) python_cmd=python3 ;;
esac
exec "$python_cmd" -B tests/integration/verify.py "$@"
