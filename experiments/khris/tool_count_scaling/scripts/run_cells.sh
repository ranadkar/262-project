#!/bin/bash
# On the box: run the cells of configs/cells_<model>_gpu.json in order (resumable), syncing each
# cell file to S3 after every episode. Stops at the first cell that exits non-zero (OOM = 3).
#   bash scripts/run_cells.sh 4b [first_index] [last_index]
set -uo pipefail
cd ~/kv4
MODEL="$1"; FIRST="${2:-0}"; LAST="${3:-99}"
PY=.runtime/venv/bin/python
S3=s3://contragent-kv-research-<aws-account>/users/khris/kv4/cells
$PY - "$MODEL" "$FIRST" "$LAST" <<'PYEOF' > /tmp/cells.txt
import json, sys
m, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
cells = json.load(open(f"configs/cells_{m}_gpu.json"))["cells"]
for i, c in enumerate(cells):
    if a <= i <= b:
        print(i, c["cond"], c["n"], c["arm"], c.get("needs", "-"))
PYEOF
while read -r i cond n arm needs; do
  if [ "$needs" = "G4" ] && [ ! -f configs/near_approved.json ]; then echo "skip $i $cond $n $arm (G4 not approved)"; continue; fi
  echo "=== cell $i: $MODEL $cond n=$n arm=$arm $(date -u +%FT%TZ)"
  $PY scripts/closedloop.py --model "$MODEL" --cond "$cond" --n "$n" --arm "$arm" --device cuda --s3 "$S3"
  rc=$?
  echo "=== cell $i exit $rc $(date -u +%FT%TZ)"
  [ $rc -eq 0 ] || exit $rc
done < /tmp/cells.txt
echo ALL_CELLS_DONE
