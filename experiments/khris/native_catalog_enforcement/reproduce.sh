#!/bin/sh
# KV6 reproduce. Paths are relative to this folder; Python = KV2's venv via .runtime/venv (-I -B).
#   sh reproduce.sh tests       # unit tests (Mac; no model)
#   sh reproduce.sh gates       # G1 (needs the release's output/), G2–G5, episode lists hash
#   sh reproduce.sh episodes    # recompute configs/episodes.json (must keep sha256 7cd69717…0a27)
#   sh reproduce.sh analysis    # results/final/summary.{md,json} from results/cells/ (frozen analysis.py)
#   sh reproduce.sh pilot       # dev pilot on the Mac (model inference, MPS)
# AWS (needs the SSO profile `contragent`): scripts/sync_code.sh, scripts/start_retry.sh,
# scripts/boxrun.sh <id> 'bash ~/kv6_bootstrap.sh', then on the box `bash scripts/chain_stage1.sh`
# or `bash scripts/chain_stage2.sh` with scripts/watchdog.py; pull with scripts/pull_results.sh.
set -e
cd "$(dirname "$0")"
PY=".runtime/venv/bin/python -I -B"
case "${1:-help}" in
  tests) $PY -m pytest -q -p no:cacheprovider tests ;;
  gates) $PY scripts/gate_g1.py; $PY scripts/gate_g2_g5.py; $PY scripts/gate_g3_g4.py; shasum -a 256 configs/episodes.json ;;
  episodes) $PY scripts/make_episodes.py ;;
  analysis) $PY scripts/analysis.py --cells results/cells --out results/final --catalogs native,pooled ;;
  pilot) sh scripts/pilot.sh ;;
  *) sed -n '2,10p' "$0" ;;
esac
