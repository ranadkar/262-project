#!/bin/sh
# KV8 test chain (REQUEST §3.5): 12 cells x the test episodes of configs/episodes.json, in the
# pre-registered order, one run_cell8.py process at a time on the Mac GPU, resumable (finished
# episodes are skipped; a finished cell is a no-op). KV7's per-cell stop rule after each cell
# (scripts/check_stop.py; on a trigger it writes results/cells/STOP and the chain stops before the
# next cell). The episodes.json SHA-256 is checked before the first cell. Ends by writing
# results/cells/CHAIN_DONE. NOT to be started before the planner's go. Run under caffeinate:
#   nohup caffeinate -i -s sh scripts/chain_test.sh > results/cells/chain_nohup.txt 2>&1 &
set -e
K8="$(cd "$(dirname "$0")/.." && pwd)"
PY="$K8/.runtime/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
D="$K8/results/cells"
LOG="$D/chain.log"
mkdir -p "$D"
WANT=a212f47b5806bfcddd7e240fd8ee99c8f367b77d538d148b1bb6f2180bf91838
GOT=$(shasum -a 256 "$K8/configs/episodes.json" | cut -c1-64)
echo "chain start $(date -u +%FT%TZ) pid $$ episodes.json $GOT" >> "$LOG"
if [ "$GOT" != "$WANT" ]; then echo "episodes.json hash mismatch" > "$D/STOP"; echo "HASH MISMATCH" >> "$LOG"; exit 4; fi
if [ -f "$D/STOP" ]; then echo "STOP file present: not starting" >> "$LOG"; exit 5; fi
for arm in HINT P_GUIDE H_GUIDE P_MASK H_MASK BASE P_BARE H_BARE P_HIDE H_HIDE P_APPEND H_APPEND; do
  echo "cell $arm start $(date -u +%FT%TZ)" >> "$LOG"
  if ! "$PY" -I -B "$K8/scripts/run_cell8.py" --arm $arm --set test --allow-test --tag cells >> "$LOG" 2>&1; then
    echo "cell $arm CRASH $(date -u +%FT%TZ)" >> "$LOG"; echo "crash in $arm" > "$D/STOP"; exit 6
  fi
  echo "cell $arm done $(date -u +%FT%TZ)" >> "$LOG"
  if ! "$PY" -I -B "$K8/scripts/check_stop.py" "4b_${arm}_native_mps" >> "$LOG" 2>&1; then
    echo "STOP RULE after $arm $(date -u +%FT%TZ)" >> "$LOG"; exit 7
  fi
done
echo "CHAIN_DONE $(date -u +%FT%TZ)" >> "$LOG"
date -u +%FT%TZ > "$D/CHAIN_DONE"
