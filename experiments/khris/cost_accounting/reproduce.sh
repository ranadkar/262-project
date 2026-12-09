#!/bin/sh
# RV2 reproduction. .runtime -> ~/ucb-capstone-runtime/RV2_cost_accounting/.runtime
# (venv -> KV2's venv, read only; tokenizer_4b/ = copy of the pinned Qwen3-4B-Instruct-2507 tokenizer
# files from KV4's HF cache). KV4/KV6/KV7/KV8 results are read-only inputs. No model, no GPU.
# The figures step refuses to run unless results/gates.json passed on the same input files.
set -e
cd "$(dirname "$0")"
PY=.runtime/venv/bin/python
case "$1" in
  test)    $PY -m pytest -q -p no:cacheprovider tests ;;
  gates)   $PY -I -B scripts/run_all.py gates ;;   # protocol A1 -> results/gates_A1.*; '--protocol original' -> results/gates.*
  tok8b)   $PY -I -B scripts/tok8b_roundtrip.py ;;
  figures) $PY -I -B scripts/run_all.py figures --tok8b "${TOK8B:-4b}" ;;
  all)     for step in test tok8b gates figures; do sh ./reproduce.sh "$step"; done ;;
  *) echo "usage: $0 test|tok8b|gates|figures|all   (TOK8B=pending skips the 8B Figure C rows; default 4b, REQUEST A1)"; exit 2 ;;
esac
