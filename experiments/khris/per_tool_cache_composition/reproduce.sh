#!/bin/sh
set -eu
cd "$(dirname "$0")"
PYTHON=".runtime/venv/bin/python"
if [ ! -x "$PYTHON" ]; then
  python3.12 -m venv .runtime/venv
  .runtime/venv/bin/pip install --no-deps -r requirements.lock
fi
case "${1:-verify}" in
  verify)
    "$PYTHON" -m pytest -q
    "$PYTHON" -m scripts.audit
    ;;
  prepare) "$PYTHON" -m scripts.data ;;
  i0) "$PYTHON" -m scripts.i0 ;;
  gates) "$PYTHON" -m scripts.gates ;;
  run) "$PYTHON" -m scripts.runner ;;
  analyze) "$PYTHON" -m scripts.analysis ;;
  *) echo 'Usage: ./reproduce.sh [verify|prepare|i0|gates|run|analyze]' >&2; exit 2 ;;
esac
