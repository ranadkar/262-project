#!/bin/sh
# P1 reproduction. .runtime -> ~/ucb-capstone-runtime/P1_parallel_tool_calls/.runtime
# (venv and sopbench are symlinks to KV2's runtime, read-only). KV4/KV5 results are read-only
# inputs. No model, no GPU; everything finishes in under a minute.
set -e
cd "$(dirname "$0")"
PY=.runtime/venv/bin/python
case "$1" in
  test)     $PY -m pytest -q -p no:cacheprovider tests ;;
  replay)   $PY scripts/replay.py ;;
  oracle)   $PY scripts/oracle.py ;;
  analysis) $PY scripts/analysis.py > /dev/null ;;
  all)      for step in test replay oracle analysis; do sh ./reproduce.sh "$step"; done ;;
  *) echo "usage: $0 test|replay|oracle|analysis|all"; exit 2 ;;
esac
