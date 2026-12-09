#!/bin/sh
# RV1 full chain (REQUEST.md §12). Stops on any gate failure. Log: results/run_full.log
set -e
cd "$(dirname "$0")/.."
PY=".runtime/venv/bin/python -I -B"
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
gate() { $PY -c "import json,sys; d=json.load(open('$1')); sys.exit(0 if d.get('$2') else 1)"; }

log "chain start; load average $(sysctl -n vm.loadavg)"
gate results/gates/g1_ext.json PASS || { log "STOP: G1-ext has not passed"; exit 1; }

mkdir -p results/sweep results/part_a
for run in 1 2; do for v in AC AC_LTL CA_G CA_L; do
  $PY scripts/sweep.py --grid configs/grid_g3.json --variant $v --out results/gates/g3_start_run$run/$v.jsonl > /dev/null
done; done
$PY scripts/gate_g3_g4.py --tag start --g4-dirs || { log "STOP: G3/G4 at the start failed"; exit 1; }

for v in AC AC_C AC_LTL CA_G CA_L; do
  log "sweep $v start; load average $(sysctl -n vm.loadavg)"
  $PY scripts/sweep.py --grid configs/grid_full.json --variant $v --out results/sweep/$v.jsonl > results/sweep/$v.log 2>&1
  if grep -q "ok=False" results/sweep/$v.log; then log "STOP: a timed verdict differed from the oracle in $v"; exit 1; fi
done

log "Part A ContrAgent start; load average $(sysctl -n vm.loadavg)"
$PY scripts/part_a_contragent.py --reps 30 --warmup 3 --out results/part_a/part_a_contragent.jsonl > results/part_a/contragent.log 2>&1
gate results/part_a/part_a_contragent_g2.json G2_contragent_PASS || { log "STOP: G2 ContrAgent failed in the timed run"; exit 1; }
log "Part A ACORN start; load average $(sysctl -n vm.loadavg)"
$PY scripts/part_a_acorn.py --reps 30 --warmup 3 --out results/part_a/part_a_acorn.jsonl > results/part_a/acorn.log 2>&1
gate results/part_a/part_a_acorn_g2.json G2_acorn_PASS || { log "STOP: G2 ACORN failed in the timed run"; exit 1; }

for run in 1 2; do for v in AC AC_LTL CA_G CA_L; do
  $PY scripts/sweep.py --grid configs/grid_g3.json --variant $v --out results/gates/g3_end_run$run/$v.jsonl > /dev/null
done; done
$PY scripts/gate_g3_g4.py --tag end --g4-dirs results/sweep || { log "STOP: G3/G4 at the end failed; no results written"; exit 1; }
log "chain end; load average $(sysctl -n vm.loadavg)"
