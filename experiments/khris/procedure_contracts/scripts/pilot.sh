#!/bin/sh
# KV7 step 4 (PLAN): G1 and the dev pilot, Qwen3-4B fp32 on the Mac (MPS), dev episodes only.
# One process at a time on the GPU. 1) NONE and BASE on the 13 dev episodes; 2) gate G1 against
# KV6's Mac pilot files (stop if it fails); 3) the other six arms in REQUEST §3.7 order.
# Resumable: run_cell7.py skips finished episodes. Writes results/pilot/pilot.log.
set -e
K7="$(cd "$(dirname "$0")/.." && pwd)"
PY="$K7/.runtime/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
LOG="$K7/results/pilot/pilot.log"
mkdir -p "$K7/results/pilot"
echo "pilot start $(date -u +%FT%TZ) pid $$" >> "$LOG"
for arm in NONE BASE; do
  echo "cell $arm start $(date -u +%FT%TZ)" >> "$LOG"
  "$PY" -I -B "$K7/scripts/run_cell7.py" --arm $arm --set dev --tag pilot >> "$LOG" 2>&1
  echo "cell $arm done $(date -u +%FT%TZ)" >> "$LOG"
done
if ! "$PY" -I -B "$K7/scripts/gate_g1.py" >> "$LOG" 2>&1; then echo "G1 script error" >> "$LOG"; exit 2; fi
if ! grep -q "^G1 PASS" "$K7/results/gates/g1.txt"; then echo "G1 FAILED: stop" >> "$LOG"; exit 3; fi
for arm in P_GUIDE P_MASK P_HIDE P_BARE HINT P_APPEND; do
  echo "cell $arm start $(date -u +%FT%TZ)" >> "$LOG"
  "$PY" -I -B "$K7/scripts/run_cell7.py" --arm $arm --set dev --tag pilot >> "$LOG" 2>&1
  echo "cell $arm done $(date -u +%FT%TZ)" >> "$LOG"
done
echo "PILOT_DONE $(date -u +%FT%TZ)" >> "$LOG"
