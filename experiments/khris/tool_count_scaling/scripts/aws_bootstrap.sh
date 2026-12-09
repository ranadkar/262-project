#!/bin/bash
# KV4 AWS bootstrap (PLAN Task 8). Run on the box as `ubuntu`; idempotent.
#   bash aws_bootstrap.sh 4b|8b [--no-tests]
# Layout: ~/kv4 (code), ~/kv4/.runtime/{venv -> ~/kv4venv, hf, sopbench, bfcl}.
# SOP-Bench comes from HF (public, CC BY-NC) onto this disk only and is checked against
# configs/data_sha256.json; it is never uploaded. Weights are shared via s3://…/models/hf/.
set -euo pipefail
MODEL_KEY="${1:?usage: aws_bootstrap.sh 4b|8b}"
BUCKET=s3://contragent-kv-research-<aws-account>
K=~/kv4
mkdir -p $K
aws s3 sync --only-show-errors $BUCKET/users/khris/kv4/code $K
mkdir -p $K/.runtime/hf $K/.runtime/sopbench $K/results/cells
aws s3 sync --only-show-errors $BUCKET/users/khris/kv4/bfcl $K/.runtime/bfcl
mkdir -p $K/results ~/KV2_acorn_kv_reuse/results && aws s3 cp --only-show-errors $BUCKET/users/khris/kv4/ref/inventory_far.json $K/results/inventory_far.mac.json
aws s3 cp --only-show-errors $BUCKET/users/khris/kv4/ref/kv2_phaseA_episodes.jsonl ~/KV2_acorn_kv_reuse/results/phaseA_episodes.jsonl

# Python env (torch from PyPI bundles CUDA on Linux)
command -v uv >/dev/null || { curl -LsSf https://astral.sh/uv/install.sh | sh; }
export PATH="$HOME/.local/bin:$PATH"
[ -x ~/kv4venv/bin/python ] || uv venv --python 3.12 ~/kv4venv
# every run (no-op when satisfied), so packages added to the lock reach an existing venv
grep -v -E '^(-e |torch==)' $K/requirements.lock | sed 's/ *#.*//' > /tmp/req.txt
uv pip install --python ~/kv4venv/bin/python -r /tmp/req.txt "$(grep '^torch==' $K/requirements.lock)"
ln -sfn ~/kv4venv $K/.runtime/venv
PY=$K/.runtime/venv/bin/python

# SOP-Bench → .runtime/sopbench/<domain>_sop, verified against the Mac's hashes
HF_HUB_OFFLINE=0 $PY - <<'EOF'
import hashlib, json, shutil
from pathlib import Path
from huggingface_hub import snapshot_download
K = Path.home() / "kv4"
want = json.loads((K / "configs/data_sha256.json").read_text())
src = Path(snapshot_download("amazon/sop-bench", repo_type="dataset", allow_patterns=["data/*"],
                             cache_dir=str(K / ".runtime/hf")))
dst = K / ".runtime/sopbench"
for rel in want["sopbench"]:
    d, f = rel.split("/", 1)
    target = dst / rel
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src / "data" / d.removesuffix("_sop") / f, target)
bad = [r for r, h in want["sopbench"].items() if hashlib.sha256((dst / r).read_bytes()).hexdigest() != h]
bad += ["bfcl/" + r for r, h in want["bfcl"].items()
        if hashlib.sha256((K / ".runtime/bfcl" / r).read_bytes()).hexdigest() != h]
if bad:
    raise SystemExit(f"data hash mismatch: {bad[:5]} (+{len(bad)-5 if len(bad) > 5 else 0})")
print("data verified:", len(want["sopbench"]), "sopbench +", len(want["bfcl"]), "bfcl files")
EOF
ln -sfn $K/.runtime/sopbench $K/vendor/ACORN/benchmarks/amazon_sopbench/data

# Weights: S3 first, else HF (pinned revision), then share to S3
HF_HUB_OFFLINE=0 MODEL_KEY=$MODEL_KEY $PY - <<'EOF'
import os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "kv4/scripts"))
from common import HF_CACHE, MODELS
mid, rev = MODELS[os.environ["MODEL_KEY"]]
folder = "models--" + mid.replace("/", "--")
s3 = f"s3://contragent-kv-research-<aws-account>/models/hf/{folder}"
subprocess.run(["aws", "s3", "sync", "--only-show-errors", s3, str(HF_CACHE / folder)], check=False)
from huggingface_hub import snapshot_download
path = snapshot_download(mid, revision=rev, cache_dir=str(HF_CACHE))
print("weights:", mid, "revision", Path(path).name)
subprocess.run(["aws", "s3", "sync", "--only-show-errors", str(HF_CACHE / folder), s3], check=False)
EOF

cd $K
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv 2>/dev/null || echo "no GPU"
$PY scripts/inventory_report.py --arm far > /tmp/inv.log 2>&1
$PY - <<'EOF'
import json
a = json.load(open("results/inventory_far.json")); b = json.load(open("results/inventory_far.mac.json"))
same = all(a[d][n]["names"] == b[d][n]["names"] for d in b for n in b[d])
print("far inventories identical to the Mac:", same)
raise SystemExit(0 if same else 1)
EOF
[ "${2:-}" = "--no-tests" ] || $PY -m pytest -q -p no:cacheprovider tests 2>&1 | tail -3
