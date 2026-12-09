#!/bin/sh
# RV1 reproduce. Run from anywhere: sh reproduce.sh <target>
# Targets: test vendor g1 pilot g3 g4 g2 part_a_pilot grids
set -e
cd "$(dirname "$0")"
PY=".runtime/venv/bin/python -I -B"
E="$(cd .. && pwd)"
case "$1" in
  test)   $PY -m pytest -q -p no:cacheprovider tests ;;
  vendor) $PY scripts/verify_vendor.py results/gates/vendor.json RV1="$PWD/vendor" \
            KV6="$E/KV6_native_catalog/vendor" P1="$E/P1_parallel_tool_calls/vendor" ;;
  grids)  $PY scripts/make_grids.py ;;
  g1)     $PY scripts/gate_g1.py ;;
  pilot)  for v in AC AC_LTL CA_G CA_L; do
            $PY scripts/sweep.py --grid configs/grid_pilot.json --variant $v --out results/pilot/$v.jsonl
          done ;;
  g3)     for run in 1 2; do for v in AC AC_LTL CA_G CA_L; do
            $PY scripts/sweep.py --grid configs/grid_g3.json --variant $v --out results/gates/g3_run$run/$v.jsonl
          done; done
          $PY scripts/gate_g3_g4.py ;;
  g4)     $PY scripts/gate_g3_g4.py ;;
  g2)     $PY scripts/part_a_contragent.py --reps 0 --warmup 0 --out results/gates/g2_contragent/part_a_contragent.jsonl
          $PY scripts/part_a_acorn.py --reps 0 --warmup 0 --out results/gates/g2_acorn/part_a_acorn.jsonl ;;
  part_a_pilot)
          $PY scripts/part_a_contragent.py --reps 10 --warmup 2 --limit 1 --out results/pilot/part_a/part_a_contragent.jsonl
          $PY scripts/part_a_acorn.py --reps 10 --warmup 2 --limit 2 --out results/pilot/part_a/part_a_acorn.jsonl ;;
  g1ext|full|analysis) ;;
  *) echo "usage: sh reproduce.sh {test|vendor|grids|g1|g1ext|pilot|g3|g4|g2|part_a_pilot|full|analysis}"; exit 2 ;;
esac
# Approved full run (REQUEST.md §12): sh reproduce.sh full ; then sh reproduce.sh analysis
if [ "$1" = "g1ext" ]; then $PY scripts/gate_g1_ext.py; fi
if [ "$1" = "full" ]; then sh scripts/run_full.sh; fi
if [ "$1" = "analysis" ]; then $PY scripts/analysis.py --sweep results/sweep --part-a results/part_a --out results/analysis; fi
