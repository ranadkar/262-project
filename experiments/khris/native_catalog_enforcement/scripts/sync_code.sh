#!/bin/sh
# Upload KV6 code + vendor + configs (no SOPBench, no runtime, no results) to the group bucket for
# the AWS box, with a sha256 manifest (configs/code_manifest.json) the box checks on arrival.
# Copied from KV5's sync_code.sh; KV6 changes: destination prefix, the manifest, excludes.
set -e
cd "$(dirname "$0")/.."
DEST=s3://contragent-kv-research-<aws-account>/users/khris/kv6/code
python3 -I -B scripts/code_manifest.py write
aws s3 sync . "$DEST" --profile "${AWS_PROFILE_NAME:-contragent}" --delete --only-show-errors \
  --exclude ".runtime/*" --exclude ".runtime" --exclude "results/*" --exclude "report/*" --exclude "*/__pycache__/*" \
  --exclude "*.pyc" --exclude ".omc/*" --exclude "*/.git/*" --exclude ".DS_Store" --exclude "*/.DS_Store"
echo "synced to $DEST"
