#!/bin/sh
# KV7 recon: regenerate every file in results/recon/ (no model, no network, about 3 minutes).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
PY="$HERE/../.runtime/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
cd "$HERE/.."
"$PY" -I -B -m pytest -p no:cacheprovider tests -q > results/tests/last_run.txt 2>&1 || { cat results/tests/last_run.txt; exit 1; }
cd "$HERE"
for s in recon_grader recon_oracle recon_logs recon_hint recon_binding recon_variants summarize; do
  echo "== $s"; "$PY" -I -B "$s.py" > "../results/recon/${s#recon_}_stdout.txt" 2>&1
done
"$PY" -I -B checksums.py
