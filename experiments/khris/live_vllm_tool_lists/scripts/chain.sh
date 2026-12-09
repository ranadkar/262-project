#!/bin/bash
# RV3 chain on the L40S box (as ubuntu, code in ~/rv3). Stages in REQUEST §4 order:
# smoke -> c1 (DYNAMIC/STABLE x on/off x 2 reps) -> G5 -> n200 (x 2 reps) -> c8. Stops at the first
# gate failure or error. Raw results go to S3 after every cell.
#   cd ~/rv3 && nohup bash scripts/chain.sh [stages] > ~/rv3_chain.log 2>&1 &
set -uo pipefail
B=s3://contragent-kv-research-<aws-account>/users/khris/rv3
STAGES="${1:-smoke,c1,n200,c8}"
cd ~/rv3
export PATH="$HOME/kvllm/bin:$HOME/.local/bin:$PATH"   # flashinfer JIT needs ninja (KV4 PROGRESS 2026-11-03)
PY="$HOME/kvllm/bin/python -I -B"
mkdir -p results/raw
up() { aws s3 sync --only-show-errors results $B/results; aws s3 cp --only-show-errors ~/rv3_chain.log $B/ || true; }
trap up EXIT
echo "=== chain start $(date -u +%FT%TZ) stages=$STAGES"
$PY scripts/box_env.py > results/box_env.json || { echo "BOX_ENV_FAIL"; exit 1; }
cat results/box_env.json
$PY - <<'PYEOF' || { echo "ENV_CHECK_FAIL"; exit 1; }
import json
e = json.load(open("results/box_env.json"))
assert e.get("vllm") == "0.31.0", e.get("vllm")
assert e["gpus"] == ["NVIDIA L40S"], e["gpus"]
assert not e["gpu_apps"], e["gpu_apps"]
assert e["model_snapshot_files"], "model snapshot missing"
print("env ok")
PYEOF
ninja --version >/dev/null || { echo "NINJA_MISSING"; exit 1; }
$PY scripts/workload.py | tee results/data_check.json | grep -q '"ok": true' || { echo "DATA_CHECK_FAIL"; exit 1; }
for st in ${STAGES//,/ }; do
  while read -r args; do
    [ -n "$args" ] || continue
    echo "=== cell $args start $(date -u +%FT%TZ)"
    $PY scripts/run_cell.py $args; rc=$?
    up
    [ $rc -eq 0 ] || { echo "CELL_FAIL rc=$rc $args"; exit 1; }
  done < <($PY scripts/list_cells.py $st)
  if [ "$st" = c1 ] || [ "$st" = n200 ]; then
    $PY scripts/check_g5.py $st || { echo "G5_FAIL $st"; up; exit 1; }
  fi
  echo "=== stage $st done $(date -u +%FT%TZ)"
done
echo "CHAIN_DONE $(date -u +%FT%TZ)"
