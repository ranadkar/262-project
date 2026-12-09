#!/bin/bash
# On the box (on-demand g6e.xlarge): PLAN Task 11 vLLM latency replay of the recorded prompts.
# Separate venv ~/kvllm (vLLM brings its own torch). STEP_M and STABLE at every N run, both
# arms, c = 1, 8, 32; 4B then 8B. Each output goes to S3 latency/ as soon as it is written.
set -uo pipefail
B=s3://contragent-kv-research-<aws-account>/users/khris/kv4
cd ~/kv4
echo "=== replay chain start $(date -u +%FT%TZ)"
df -h / | tail -1; free -g | sed -n 2p
aws s3 sync --only-show-errors $B/cells results/cells --exclude "*" --include "*_cuda.prompts.jsonl.gz"
export PATH="$HOME/.local/bin:$PATH"
[ -x ~/kvllm/bin/python ] || uv venv --python 3.12 ~/kvllm
# a release at least two weeks old
uv pip install --python ~/kvllm/bin/python vllm --exclude-newer 2026-10-15 || { echo "VLLM_INSTALL_FAIL"; exit 1; }
~/kvllm/bin/python -c "import vllm, torch; print('vllm', vllm.__version__, 'torch', torch.__version__)" || { echo "VLLM_IMPORT_FAIL"; exit 1; }
# flashinfer JIT-builds its sampling kernels on first use and needs ninja on PATH
# (2026-11-03: engine startup died with FileNotFoundError 'ninja').
uv pip install --python ~/kvllm/bin/python ninja --exclude-newer 2026-10-15 || { echo "NINJA_INSTALL_FAIL"; exit 1; }
export PATH="$HOME/kvllm/bin:$PATH"
ninja --version || { echo "NINJA_MISSING"; exit 1; }
C4=4b_STEP_M_native_na_cuda,4b_STABLE_native_far_cuda,4b_STABLE_25_far_cuda,4b_STABLE_50_far_cuda,4b_STABLE_100_far_cuda,4b_STABLE_200_far_cuda,4b_STABLE_25_near_cuda,4b_STABLE_50_near_cuda
C8=8b_STEP_M_native_na_cuda,8b_STABLE_native_far_cuda,8b_STABLE_25_far_cuda,8b_STABLE_50_far_cuda,8b_STABLE_100_far_cuda,8b_STABLE_25_near_cuda,8b_STABLE_50_near_cuda
for m in 4b 8b; do
  if [ $m = 4b ]; then cells=$C4; else cells=$C8; fi
  for k in 1 8 32; do
    out=results/latency_${m}_c${k}.jsonl
    rm -f $out
    echo "=== replay $m c=$k $(date -u +%FT%TZ)"
    ~/kvllm/bin/python scripts/replay_vllm.py --model $m --cells $cells --concurrency $k --out $out \
      || { echo "REPLAY_FAIL $m c$k"; exit 1; }
    aws s3 cp --only-show-errors $out $B/latency/
    echo "=== replay $m c=$k done $(date -u +%FT%TZ)"
  done
done
echo "CHAIN_REPLAY_DONE $(date -u +%FT%TZ)"
