#!/bin/bash
# On the box (PLAN Tasks 9–10): near 4B cells → 8B bootstrap → G5 → 8B cells (STABLE@100 last:
# most expensive, most likely to OOM; run_cells.sh stops at the first non-zero exit).
set -uo pipefail
B=s3://contragent-kv-research-<aws-account>/users/khris/kv4
cd ~/kv4
echo "=== chain start $(date -u +%FT%TZ)"
# 4b near cells 8-10 done 2026-11-03T05:09Z (first run of this chain)
bash ~/aws_bootstrap.sh 8b || { echo "BOOTSTRAP_8B_FAIL"; exit 1; }
PY=.runtime/venv/bin/python
# --arm far: step-list conds are labelled "na" by closedloop itself (--arm na is rejected)
$PY scripts/closedloop.py --model 8b --cond STEP --n native --arm far --device cuda --rows 1 --out results/g5_8b_STEP.jsonl
$PY - <<'PYEOF' || { echo "G5_FAIL"; aws s3 cp results/g5_8b_STEP.jsonl $B/gates/; exit 1; }
import json
rs = [json.loads(l) for l in open("results/g5_8b_STEP.jsonl")]
errs = [r for r in rs if r.get("error") or r.get("status") == "error"]
think = sum("<think>" in (d.get("text") or "") for r in rs for d in r.get("decisions", []))
print(f"G5: episodes {len(rs)} errors {len(errs)} think {think} ok {sum(bool(r.get('ok')) for r in rs)}")
raise SystemExit(0 if len(rs) == 5 and not errs and think == 0 else 1)
PYEOF
echo "G5_PASS"; aws s3 cp --only-show-errors results/g5_8b_STEP.jsonl $B/gates/
bash scripts/run_cells.sh 8b 0 6 || echo "8b far rc=$?"
bash scripts/run_cells.sh 8b 8 11 || echo "8b rest rc=$?"
bash scripts/run_cells.sh 8b 7 7 || echo "8b N=100 rc=$?"
echo "CHAIN_REST_DONE $(date -u +%FT%TZ)"
