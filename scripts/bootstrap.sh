#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "$(uname -s)" in
  MINGW*|MSYS*) exec python -B scripts/bootstrap.py "$@" ;;
  *) exec python3 -B scripts/bootstrap.py "$@" ;;
esac
