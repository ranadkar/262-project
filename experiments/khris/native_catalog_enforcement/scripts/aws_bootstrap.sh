#!/bin/bash
# KV6 box setup (run on the KV4/KV5 L40S box as `ubuntu`; idempotent). Adapted from KV5's
# aws_bootstrap.sh: KV6 code from S3 (manifest-checked), KV4's venv and HF cache on this disk by
# symlink (pinned Qwen3-4B and Qwen3-8B revisions must already be there), and a fresh SOPBench
# clone at the pinned commit without the released trajectories (except the one file a test reads).
#   bash aws_bootstrap.sh
set -euo pipefail
B=s3://contragent-kv-research-<aws-account>/users/khris/kv6
K=~/kv6
SHA=8790ed7406acbd22270f90bd1c4038de3fc5db8f
[ -x ~/kv4venv/bin/python ] && [ -d ~/kv4/.runtime/hf ] || { echo "KV4 runtime missing on this box"; exit 1; }
mkdir -p $K
aws s3 sync --only-show-errors --delete --exact-timestamps $B/code $K --exclude "results/*" --exclude ".runtime/*"
mkdir -p $K/.runtime/src $K/results
ln -sfn ~/kv4venv $K/.runtime/venv
ln -sfn ~/kv4/.runtime/hf $K/.runtime/hf
S=$K/.runtime/src/SOPBench
if [ ! -d $S/.git ]; then
  git init -q $S
  git -C $S remote add origin https://github.com/Leezekun/SOPBench.git
  git -C $S fetch -q --depth 1 --filter=blob:none origin $SHA
  git -C $S sparse-checkout set --no-cone '/*' '!/output/*' \
    '/output/bank/ast_gpt-4.1-mode_fc-dep_full-fmt_structured-tool_full-shuffle_False.json'
  git -C $S checkout -q FETCH_HEAD
fi
[ "$(git -C $S rev-parse HEAD)" = "$SHA" ] || { echo "SOPBench commit mismatch"; exit 1; }
echo "SOPBench at $(git -C $S rev-parse HEAD), $(du -sh $S | cut -f1)"
cd $K
PY=".runtime/venv/bin/python -I -B"
$PY scripts/code_manifest.py check
$PY - <<'PYEOF'
import json, sys
from pathlib import Path
sys.path.insert(0, "scripts")
import common
for k, (mid, rev) in common.MODELS.items():
    snap = common.HF_CACHE / ("models--" + mid.replace("/", "--")) / "snapshots" / rev
    if not snap.is_dir():
        raise SystemExit(f"{k} weights missing: {snap}")
    print(k, mid, rev, sorted(p.name for p in snap.iterdir())[:4], "...")
import torch, transformers, numpy, yaml
print("torch", torch.__version__, "cuda", torch.version.cuda, "transformers", transformers.__version__,
      "numpy", numpy.__version__, "gpu", torch.cuda.get_device_name(0))
PYEOF
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
echo BOOTSTRAP_OK
