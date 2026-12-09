#!/bin/sh
# KV8 reproduction. Mac (Apple silicon, MPS), Qwen3-4B fp32. Needs:
#   ~/ucb-capstone-runtime/KV2_acorn_kv_reuse/.runtime/venv          (Python 3.12, torch 2.14.1, transformers 5.20.2)
#   ~/ucb-capstone-runtime/KV6_native_catalog/.runtime/src/SOPBench  (UCSB SOPBench at 8790ed74)
#   .runtime/hf  (HF cache with Qwen/Qwen3-4B-Instruct-2507 @ cdbee75f; KV8 uses an APFS clone of KV7's)
# Usage: sh reproduce.sh tests | episodes | gates | pilot | test | analysis
# (the test chain and the analysis only after the planner's go; see PROGRESS.md)
set -e
K8="$(cd "$(dirname "$0")" && pwd)"
PY="$K8/.runtime/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
step="${1:-tests}"
run_tests() {
  "$PY" -I -B -m pytest -p no:cacheprovider "$K8/tests" --ignore="$K8/tests/kv7" -q   # KV8's tests
  "$PY" -I -B -m pytest -p no:cacheprovider "$K8/tests/kv7" -q                       # KV7's suite, byte for byte
}
case "$step" in
  tests) run_tests ;;
  episodes) "$PY" -I -B "$K8/scripts/make_episodes.py" ;;     # configs/episodes.json, sha256 a212f47b...1838
  gates) "$PY" -I -B "$K8/scripts/gates.py" --workers 12 ;;   # G2-G5, results/gates/
  pilot) caffeinate -i -s sh "$K8/scripts/pilot.sh" ;;        # G1 + dev pilot, results/pilot/
  test) caffeinate -i -s sh "$K8/scripts/chain_test.sh" ;;    # 12 cells x 96 test episodes
  analysis) "$PY" -I -B "$K8/scripts/analysis.py" ;;          # results/analysis/summary.{json,md}
  *) echo "unknown step $step"; exit 2 ;;
esac
