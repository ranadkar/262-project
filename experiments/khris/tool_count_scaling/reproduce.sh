#!/bin/sh
# KV4 reproduction. .runtime -> ~/ucb-capstone-runtime/KV4_distractor_scaling/.runtime
# (hf = APFS clone of KV3's HF cache; venv and sopbench are symlinks to KV2's runtime, read-only;
# bfcl = copy of bfcl_eval/data). KV2/KV3 results are read-only inputs.
set -e
cd "$(dirname "$0")"
PY=.runtime/venv/bin/python
CL="$PY scripts/closedloop.py"
case "$1" in
  test)  $PY -m pytest -q -p no:cacheprovider tests ;;
  g2)    $CL --model 4b --cond STABLE --n native --device mps --rows 1 --out results/cells/g2_4b_STABLE.jsonl > results/g2.log 2>&1
         $PY scripts/gates_kv4.py g2 --cells results/cells/g2_4b_STABLE.jsonl ;;
  mac)   for c in STEP_M FULLINV HINT; do
           $CL --model 4b --cond $c --n native --arm far --device mps > results/mac_$c.log 2>&1; done ;;
  inventory) $PY scripts/inventory_report.py --arm far ;;
  analysis) $PY scripts/analysis.py --results results --kv2 ../KV2_acorn_kv_reuse/results
         $PY scripts/posthoc.py --results results > /dev/null ;;
  # all = everything that runs on the Mac from the recorded results (GPU cells and the vLLM
  # replay ran on AWS: scripts/chain_*.sh, see PLAN.md Tasks 8-11 and PROGRESS.md)
  all)   "$0" test && "$0" analysis ;;
  *) echo "usage: $0 test|g2|mac|inventory|analysis|all  (GPU steps: see PLAN.md Tasks 8-11)"; exit 2 ;;
esac
