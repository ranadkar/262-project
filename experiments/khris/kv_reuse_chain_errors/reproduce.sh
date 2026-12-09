#!/bin/sh
# KV3 reproduction. .runtime -> ~/ucb-capstone-runtime/KV3_staleness_vs_propagation/.runtime
# (hf = APFS clone of KV2's HF cache; venv and sopbench are symlinks to KV2's runtime, read-only).
# Inputs read (never written) from ../KV2_acorn_kv_reuse/results/.
set -e
cd "$(dirname "$0")"
PY=.runtime/venv/bin/python
KV2=../KV2_acorn_kv_reuse/results
G="$PY scripts/gates_kv3.py"
case "$1" in
  test)     $PY -m pytest -q -p no:cacheprovider tests ;;
  g1)       $PY scripts/gates.py --episodes $KV2/phaseA_episodes.jsonl --out results/gates_kv2_repro.json > results/g1.log 2>&1; $G g1 ;;
  g4)       $PY scripts/closedloop.py --mode PC_H --stale chain --rows 1 --out results/gate4_ownchain_PC_H.jsonl > results/g4.log 2>&1; $G g4 ;;
  g3)       $PY scripts/closedloop.py --mode EXACT_H --stale exact --rows 2 --out results/gate3_ownexact_EXACT_H.jsonl > results/g3.log 2>&1; $G g3 ;;
  g2)       $PY scripts/tfchain.py --max-i 1 --out results/tfchain.jsonl > results/g2.log 2>&1; $G g2 ;;
  gates)    for g in g1 g4 g3 g2; do sh "$0" $g; done ;;
  tfchain)  $PY scripts/tfchain.py --out results/tfchain.jsonl > results/tfchain.log 2>&1 ;;
  ownexact) for m in PC_H CB15_H EPIC128_H; do
              $PY scripts/closedloop.py --mode $m --stale exact --out results/ownexact_$m.jsonl > results/ownexact_$m.log 2>&1; done ;;
  ownchain) $PY scripts/closedloop.py --mode EPIC128_H --stale chain --out results/ownchain_EPIC128_H.jsonl > results/ownchain_EPIC128_H.log 2>&1 ;;
  main)     for s in tfchain ownexact ownchain; do sh "$0" $s; done ;;
  analyze)  $PY scripts/analysis.py && $PY scripts/posthoc.py ;;  # posthoc.py is post-hoc, not pre-registered
  all)      for s in test gates main analyze; do sh "$0" $s; done ;;
  *) echo "usage: $0 test|g1|g2|g3|g4|gates|tfchain|ownexact|ownchain|main|analyze|all"; exit 2 ;;
esac
