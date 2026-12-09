#!/bin/bash
# KV6 Stage 2 on the box (REQUEST §3.7 as amended by A2): Qwen3-4B only, pooled catalog.
# Copy of chain_stage1.sh, adapted. A: test suite; gates G2-G5 rerun and compared with the Mac's
# counts + episodes hash (stop if different). B: 4B pooled, 84 test episodes per cell, order NONE,
# BLOCK, STABLE, STEP, APPEND; pilot stop rule after each cell (scripts/check_stop.py).
# Cells go to results/stage2/<cell>.*; results synced to S3 every 5 minutes and after every
# cell; resumable (run_cell skips done episodes). Stops at the first failure.
#   cd ~/kv6 && nohup bash scripts/chain_stage2.sh > ~/chain_stage2.log 2>&1 &
set -uo pipefail
B=s3://contragent-kv-research-<aws-account>/users/khris/kv6
cd ~/kv6
PY=".runtime/venv/bin/python -I -B"
mkdir -p results/gates results/stage2
up() { aws s3 sync --only-show-errors results $B/results; aws s3 cp --only-show-errors ~/chain_stage2.log $B/ || true; }
( while true; do sleep 300; up; done ) & SYNCPID=$!
trap 'kill $SYNCPID 2>/dev/null; up' EXIT
echo "=== A start $(date -u +%FT%TZ)"
$PY -m pytest -q -p no:cacheprovider tests > results/tests_box_stage2.txt 2>&1; rc=$?
tail -1 results/tests_box_stage2.txt
[ $rc -eq 0 ] || { echo "TESTS_FAIL"; exit 1; }
$PY scripts/gate_g2_g5.py > results/gates_g2_g5_stdout_stage2.txt 2>&1 || { echo "G2G5_RUN_FAIL"; exit 1; }
$PY scripts/gate_g3_g4.py > results/gates_g3_g4_stdout_stage2.txt 2>&1 || { echo "G3G4_RUN_FAIL"; exit 1; }
$PY scripts/compare_gates.py || { echo "GATES_DIFFER"; exit 1; }
up
echo "=== A done $(date -u +%FT%TZ)"
for arm in NONE BLOCK STABLE STEP APPEND; do
  cell=4b_${arm}_pooled_cuda
  echo "=== $cell start $(date -u +%FT%TZ)"
  $PY scripts/run_cell.py --model 4b --arm $arm --catalog pooled --set test --allow-test --device cuda --tag stage2 \
    || { echo "RUN_FAIL $cell"; exit 1; }
  $PY scripts/check_stop.py --tag stage2 --cell $cell --set test || { echo "STOP_RULE_TRIGGERED $cell"; exit 1; }
  up
  echo "=== $cell done $(date -u +%FT%TZ)"
done
echo "CHAIN_STAGE2_DONE $(date -u +%FT%TZ)"
