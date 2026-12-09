#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
.venv/bin/python - <<'PY'
from pathlib import Path
from huggingface_hub import snapshot_download
p=Path('/tmp/ucb-qwen3-4b')
if not (p/'model-00002-of-00003.safetensors').exists():
 snapshot_download('Qwen/Qwen3-4B-Instruct-2507',revision='cdbee75f17c01a7cc42f958dc650907174af0554',local_dir=str(p))
PY
.venv/bin/python -m pytest tests -q
.venv/bin/python scripts/run_e5.py
.venv/bin/python scripts/audit_e5.py
.venv/bin/python scripts/validate_cache_logits.py
.venv/bin/python scripts/build_report.py
cd ../..
node Experiments/E3_2026-10-05/scripts/export_report.mjs presentation/slides/e5-report/index.tsx Experiments/E5_2026-10-05/report
