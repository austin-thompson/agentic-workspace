#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "$(uname -s)" in
  MINGW*|MSYS*) exec python -B scripts/health_check.py "$@" ;;
  *) exec python3 -B scripts/health_check.py "$@" ;;
esac
