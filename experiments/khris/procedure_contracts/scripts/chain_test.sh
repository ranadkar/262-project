#!/bin/sh
# KV7 step 6 (PLAN): the 8 test cells x 102 episodes, REQUEST §3.7 order, one process at a time on
# the Mac GPU, resumable (run_cell7.py skips finished episodes). Stop rule after each cell
# (scripts/check_stop.py; trigger file results/cells/STOP stops the chain before the next cell).
# Ends by writing results/cells/CHAIN_DONE. Run under caffeinate:
#   nohup caffeinate -i -s sh scripts/chain_test.sh > results/cells/chain_nohup.txt 2>&1 &
set -e
K7="$(cd "$(dirname "$0")/.." && pwd)"
PY="$K7/.runtime/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
D="$K7/results/cells"
LOG="$D/chain.log"
mkdir -p "$D"
WANT=ca3e3d07a7e7e32eebcc4d2a06b4beecca8b585e5264f478dcca31c5a158de40
GOT=$(shasum -a 256 "$K7/configs/episodes.json" | cut -c1-64)
echo "chain start $(date -u +%FT%TZ) pid $$ episodes.json $GOT" >> "$LOG"
if [ "$GOT" != "$WANT" ]; then echo "episodes.json hash mismatch" > "$D/STOP"; echo "HASH MISMATCH" >> "$LOG"; exit 4; fi
if [ -f "$D/STOP" ]; then echo "STOP file present: not starting" >> "$LOG"; exit 5; fi
for arm in NONE BASE P_GUIDE P_MASK P_HIDE P_BARE HINT P_APPEND; do
  echo "cell $arm start $(date -u +%FT%TZ)" >> "$LOG"
  if ! "$PY" -I -B "$K7/scripts/run_cell7.py" --arm $arm --set test --allow-test --tag cells >> "$LOG" 2>&1; then
    echo "cell $arm CRASH $(date -u +%FT%TZ)" >> "$LOG"; echo "crash in $arm" > "$D/STOP"; exit 6
  fi
  echo "cell $arm done $(date -u +%FT%TZ)" >> "$LOG"
  if ! "$PY" -I -B "$K7/scripts/check_stop.py" "4b_${arm}_native_mps" >> "$LOG" 2>&1; then
    echo "STOP RULE after $arm $(date -u +%FT%TZ)" >> "$LOG"; exit 7
  fi
done
echo "CHAIN_DONE $(date -u +%FT%TZ)" >> "$LOG"
date -u +%FT%TZ > "$D/CHAIN_DONE"
