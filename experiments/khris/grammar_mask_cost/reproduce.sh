#!/bin/sh
# Requires uv, Python 3.12 and network access for the first model download (~1.5 GB).
# Overwrites results/. Copy the folder first to keep this run.
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$TASK_ROOT"
mkdir -p .runtime results
tar -xzf ../E0_E1_2026-10-04/vendor/ContrAgent-e517b359.tar.gz -C .runtime
uv venv --python 3.12 .runtime/venv
uv pip install --python .runtime/venv/bin/python -r requirements.lock
export PYTHONPATH="$TASK_ROOT/.runtime/ContrAgent"   # iCloud hides .pth files; see README
PY=.runtime/venv/bin/python
$PY -m pytest tests -q -p no:cacheprovider --junitxml=results/e2_tests.xml
$PY scripts/run_e2.py > results/e2_run.log 2>&1          # Parts 0, A, B, C, timing (CPU)
(cd scripts && ../$PY run_e2_model.py > ../results/e2_model_run.log 2>&1)   # Part D (model)
(cd scripts && ../$PY run_e2_mass.py > ../results/e2_mass_run.log 2>&1)     # Part D2 (model)
