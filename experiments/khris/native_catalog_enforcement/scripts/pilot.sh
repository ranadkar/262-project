#!/bin/sh
# KV6 pilot (REQUEST §3.6 "Pilot"), dev episodes only, Qwen3-4B fp32 on the Mac (MPS).
# 1) NONE and BLOCK, native catalog, all 13 dev episodes.
# 2) One dev episode per arm and catalog size: bank:transfer_funds#0 (the first dev episode in
#    configs/episodes.json order whose gate is closed at step 0). Native NONE/BLOCK for it come
#    from step 1. Resumable: run_cell.py skips finished episodes.
set -e
K6="$(cd "$(dirname "$0")/.." && pwd)"
PY="$HOME/ucb-capstone-runtime/KV2_acorn_kv_reuse/.runtime/venv/bin/python -I -B"
ONE="bank:transfer_funds#0"
cd "$K6"
for arm in NONE BLOCK; do $PY scripts/run_cell.py --model 4b --arm $arm --catalog native --set dev; done
for arm in STEP STABLE APPEND; do $PY scripts/run_cell.py --model 4b --arm $arm --catalog native --set dev --ids "$ONE"; done
for arm in NONE BLOCK STEP STABLE APPEND; do $PY scripts/run_cell.py --model 4b --arm $arm --catalog pooled --set dev --ids "$ONE"; done
echo PILOT_DONE
