#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs slot_cache
exec ../../../experiments/raj/refund_benchmark/vendor/llama.cpp/build-cuda/bin/llama-server \
 --model ../../../experiments/raj/refund_benchmark/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
 --alias Qwen3-4B-Instruct-2507-Q4_K_M --host 127.0.0.1 --port 8091 \
 --n-gpu-layers 99 --ctx-size 8192 --parallel 1 --threads 6 --threads-batch 6 \
 --jinja --seed 20261027 --temp 0 --cache-prompt --cache-reuse 0 --cache-ram 0 \
 --no-cache-idle-slots --slot-save-path "$PWD/slot_cache" --metrics
