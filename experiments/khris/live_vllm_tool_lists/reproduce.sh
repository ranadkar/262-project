#!/bin/bash
# RV3 reproduce.
#   ./reproduce.sh test       # unit tests (Mac, no GPU; fake server)
#   ./reproduce.sh data       # data check: logged n_prompt == token ids, n_out matches (817 decisions)
#   ./reproduce.sh analysis   # frozen analysis over results/raw -> results/tables.md, results/analysis/
#   ./reproduce.sh box        # (on the L40S box, as ubuntu, code in ~/rv3) the full chain: smoke, c1, n200, c8
# AWS side (Mac): scripts/sync_code.sh; GPUW_HOURS=4.5 scripts/gpuw start <id>; scripts/boxrun.sh <id> '<cmd>'
# to launch `bash scripts/chain.sh` + scripts/watchdog.py under nohup (see PROGRESS.md); scripts/pull_results.sh.
set -euo pipefail
cd "$(dirname "$0")"
PY=.runtime/venv/bin/python
case "${1:-analysis}" in
  test) $PY -m pytest -q -p no:cacheprovider tests ;;
  data) $PY scripts/workload.py ;;
  analysis) $PY scripts/analysis.py results ;;
  box) bash scripts/chain.sh ;;
  *) echo "usage: $0 test|data|analysis|box"; exit 1 ;;
esac
