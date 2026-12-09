#!/bin/sh
# KV8 G1 and the dev pilot (REQUEST §3.4), Qwen3-4B fp32 on the Mac (MPS), dev episodes only.
# One run_cell8.py process at a time on the GPU. 1) the seven rerun arms on the 13 dev episodes, in
# REQUEST §3.5 order, each followed by gate G1 for that arm against KV7's pilot files (stop on the
# first difference); 2) the five H arms. Resumable: run_cell8.py skips finished episodes.
# Run under caffeinate:  nohup caffeinate -i -s sh scripts/pilot.sh > results/pilot/pilot_nohup.txt 2>&1 &
set -e
K8="$(cd "$(dirname "$0")/.." && pwd)"
PY="$K8/.runtime/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
LOG="$K8/results/pilot/pilot.log"
mkdir -p "$K8/results/pilot"
echo "pilot start $(date -u +%FT%TZ) pid $$" >> "$LOG"
for arm in HINT P_GUIDE P_MASK BASE P_BARE P_HIDE P_APPEND; do
  echo "cell $arm start $(date -u +%FT%TZ)" >> "$LOG"
  "$PY" -I -B "$K8/scripts/run_cell8.py" --arm $arm --set dev --tag pilot >> "$LOG" 2>&1
  echo "cell $arm done $(date -u +%FT%TZ)" >> "$LOG"
  if ! "$PY" -I -B "$K8/scripts/gate_g1.py" $arm >> "$LOG" 2>&1; then echo "G1 FAILED at $arm: stop $(date -u +%FT%TZ)" >> "$LOG"; exit 3; fi
done
if ! grep -q "^G1 PASS$" "$K8/results/gates/g1.txt"; then echo "G1 not complete/passed: stop" >> "$LOG"; exit 3; fi
echo "G1 PASS (7 arms) $(date -u +%FT%TZ)" >> "$LOG"
for arm in H_GUIDE H_MASK H_BARE H_HIDE H_APPEND; do
  echo "cell $arm start $(date -u +%FT%TZ)" >> "$LOG"
  "$PY" -I -B "$K8/scripts/run_cell8.py" --arm $arm --set dev --tag pilot >> "$LOG" 2>&1
  echo "cell $arm done $(date -u +%FT%TZ)" >> "$LOG"
done
"$PY" -I -B "$K8/scripts/summarize_pilot.py" >> "$LOG" 2>&1 || echo "summary script error" >> "$LOG"
echo "PILOT_DONE $(date -u +%FT%TZ)" >> "$LOG"
