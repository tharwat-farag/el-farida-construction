#!/usr/bin/env sh
# Lightweight cron-compatible wrapper for SiteLedger Data Engineering Pipeline.
set -eu

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if [ -x "$REPO_ROOT/backend/.venv/bin/python" ]; then
  PYTHON_BIN="$REPO_ROOT/backend/.venv/bin/python"
fi

export PYTHONPATH="$REPO_ROOT${PYTHONPATH:+:$PYTHONPATH}"
cd "$REPO_ROOT"
exec "$PYTHON_BIN" -m data_platform.runner "$@"
