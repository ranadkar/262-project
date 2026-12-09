#!/bin/sh
# KV2 reproduction. Runtime (venv, HF cache, SOP-Bench packs) lives outside iCloud at
# ~/ucb-capstone-runtime/KV2_acorn_kv_reuse/.runtime, symlinked as .runtime.
set -e
cd "$(dirname "$0")"
PY=.runtime/venv/bin/python
case "$1" in
  setup)
    python3.12 -m venv .runtime/venv
    $PY -m pip install -r requirements.lock
    # SOP-Bench packs: https://huggingface.co/datasets/amazon/sop-bench -> .runtime/sopbench/<domain>_sop/
    ;;
  test)     $PY -m pytest -q -p no:cacheprovider tests ;;
  phaseA)   $PY scripts/collect.py --rows 12 --out results/phaseA_episodes.jsonl ;;
  gates)    $PY scripts/gates.py ;;
  phaseB)   $PY scripts/evaluate.py --out results/phaseB_decisions.jsonl ;;
  phaseC)   for m in STABLE PC_H CB15_H; do $PY scripts/closedloop.py --mode $m > results/phaseC_$m.log 2>&1; done ;;
  analyze)  $PY scripts/analysis.py ;;
  *) echo "usage: $0 setup|test|phaseA|gates|phaseB|phaseC|analyze"; exit 2 ;;
esac
