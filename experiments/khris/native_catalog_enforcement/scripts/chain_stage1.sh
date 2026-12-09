#!/bin/bash
# KV6 on the box: (A) checks and dev runs, then (B) the Stage 1 chain (REQUEST §3.7).
# A: test suite; gates G2-G5 rerun and compared with the Mac's counts + episodes hash (stop if
#    different); smoke: one native dev episode per model; Stage 2 estimate: one pooled dev
#    episode per model in NONE and STEP (a failure there is recorded, the chain goes on).
# B: native catalog, 84 test episodes per cell; per model NONE, BLOCK, STABLE, STEP, APPEND; 4B
#    then 8B. After each cell the pilot stop rule (scripts/check_stop.py); stop on a trigger.
# Results are synced to S3 every 5 minutes and after every cell. Resumable (run_cell skips done
# episodes). Stops at the first failure.
set -uo pipefail
B=s3://contragent-kv-research-<aws-account>/users/khris/kv6
cd ~/kv6
PY=".runtime/venv/bin/python -I -B"
ONE="bank:transfer_funds#0"
up() { aws s3 sync --only-show-errors results $B/results; aws s3 cp --only-show-errors ~/chain_stage1.log $B/ || true; }
( while true; do sleep 300; up; done ) & SYNCPID=$!
trap 'kill $SYNCPID 2>/dev/null; up' EXIT
echo "=== A start $(date -u +%FT%TZ)"
$PY -m pytest -q -p no:cacheprovider tests > results/tests_box.txt 2>&1; rc=$?
tail -1 results/tests_box.txt
[ $rc -eq 0 ] || { echo "TESTS_FAIL"; exit 1; }
$PY scripts/gate_g2_g5.py > results/gates_g2_g5_stdout.txt 2>&1 || { echo "G2G5_RUN_FAIL"; exit 1; }
$PY scripts/gate_g3_g4.py > results/gates_g3_g4_stdout.txt 2>&1 || { echo "G3G4_RUN_FAIL"; exit 1; }
$PY scripts/compare_gates.py || { echo "GATES_DIFFER"; exit 1; }
for m in 4b 8b; do
  $PY scripts/run_cell.py --model $m --arm NONE --catalog native --set dev --ids "$ONE" --device cuda --tag smoke \
    || { echo "SMOKE_FAIL $m"; exit 1; }
done
for m in 4b 8b; do for arm in NONE STEP; do
  $PY scripts/run_cell.py --model $m --arm $arm --catalog pooled --set dev --ids "$ONE" --device cuda --tag stage2est \
    || echo "POOLED_DEV_FAIL $m $arm rc=$?"
done; done
up
echo "=== A done $(date -u +%FT%TZ)"
for m in 4b 8b; do for arm in NONE BLOCK STABLE STEP APPEND; do
  cell=${m}_${arm}_native_cuda
  echo "=== $cell start $(date -u +%FT%TZ)"
  $PY scripts/run_cell.py --model $m --arm $arm --catalog native --set test --allow-test --device cuda --tag stage1 \
    || { echo "RUN_FAIL $cell"; exit 1; }
  $PY scripts/check_stop.py --tag stage1 --cell $cell --set test || { echo "STOP_RULE_TRIGGERED $cell"; exit 1; }
  up
  echo "=== $cell done $(date -u +%FT%TZ)"
done; done
echo "CHAIN_STAGE1_DONE $(date -u +%FT%TZ)"
