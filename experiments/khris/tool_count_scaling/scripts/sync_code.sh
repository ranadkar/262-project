#!/bin/sh
# Upload KV4 code (no SOP-Bench, no runtime, no results) to the group bucket for the AWS boxes.
set -e
cd "$(dirname "$0")/.."
BASE=s3://contragent-kv-research-<aws-account>/users/khris/kv4
DEST=$BASE/code
aws s3 sync . "$DEST" --profile "${AWS_PROFILE_NAME:-contragent}" --delete --only-show-errors \
  --exclude ".runtime/*" --exclude ".runtime" --exclude "results/*" --exclude "*/__pycache__/*" \
  --exclude "*.pyc" --exclude ".omc/*" --exclude "*/.git/*" --exclude ".DS_Store" --exclude "*/.DS_Store" \
  --exclude "vendor/ACORN/benchmarks/amazon_sopbench/data/*" --exclude "vendor/ACORN/results/*"
aws s3 cp results/inventory_far.json "$BASE/ref/inventory_far.json" --profile "${AWS_PROFILE_NAME:-contragent}" --only-show-errors
aws s3 sync "$HOME/ucb-capstone-runtime/KV4_distractor_scaling/.runtime/bfcl" "$BASE/bfcl" --profile "${AWS_PROFILE_NAME:-contragent}" --only-show-errors
aws s3 cp ../KV2_acorn_kv_reuse/results/phaseA_episodes.jsonl "$BASE/ref/kv2_phaseA_episodes.jsonl" --profile "${AWS_PROFILE_NAME:-contragent}" --only-show-errors
echo "synced to $DEST"
