#!/bin/sh
# KV7 reproduction. Mac (Apple silicon, MPS), Qwen3-4B fp32. Needs:
#   ~/ucb-capstone-runtime/KV2_acorn_kv_reuse/.runtime/venv          (Python 3.12, torch 2.14.1, transformers 5.20.2)
#   ~/ucb-capstone-runtime/KV6_native_catalog/.runtime/src/SOPBench  (UCSB SOPBench at 8790ed74)
#   .runtime/hf  (HF cache with Qwen/Qwen3-4B-Instruct-2507 @ cdbee75f; KV7 uses an APFS clone of KV6's)
# Usage: sh reproduce.sh tests | recon | episodes | gates | pilot | test | analysis | all
set -e
K7="$(cd "$(dirname "$0")" && pwd)"
PY="$K7/.runtime/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
step="${1:-analysis}"
run_tests() { "$PY" -I -B -m pytest -p no:cacheprovider "$K7/tests" -q; }
case "$step" in
  tests) run_tests ;;
  recon) sh "$K7/scripts/run_all.sh" ;;                       # step 0 feasibility outputs (results/recon/)
  episodes) "$PY" -I -B "$K7/scripts/make_episodes.py" ;;     # configs/episodes.json, sha256 ca3e3d07...de40
  gates) "$PY" -I -B "$K7/scripts/gates.py" --workers 12 ;;   # G2-G5, results/gates/ (about 5 min)
  pilot) sh "$K7/scripts/pilot.sh"; "$PY" -I -B "$K7/scripts/summarize_pilot.py" ;;  # G1 + dev pilot (about 1 h)
  test) caffeinate -i -s sh "$K7/scripts/chain_test.sh" ;;    # 8 cells x 102 test episodes (about 7 h)
  analysis) "$PY" -I -B "$K7/scripts/analysis.py" ;;          # results/analysis/summary.{json,md}
  all) run_tests; sh "$K7/scripts/run_all.sh"; "$PY" -I -B "$K7/scripts/make_episodes.py"
       "$PY" -I -B "$K7/scripts/gates.py" --workers 12; sh "$K7/scripts/pilot.sh"
       caffeinate -i -s sh "$K7/scripts/chain_test.sh"; "$PY" -I -B "$K7/scripts/analysis.py" ;;
  *) echo "unknown step $step"; exit 2 ;;
esac
