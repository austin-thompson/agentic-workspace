#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "$(uname -s)" in
  MINGW*|MSYS*) exec python -B tests/integration/verify.py "$@" ;;
  *) exec python3 -B tests/integration/verify.py "$@" ;;
esac
