#!/bin/sh
# Upload RV3 code + configs + data (no runtime, no results) to the group bucket for the box.
set -e
cd "$(dirname "$0")/.."
DEST=s3://contragent-kv-research-<aws-account>/users/khris/rv3/code
aws s3 sync . "$DEST" --profile contragent --delete --only-show-errors \
  --exclude ".runtime/*" --exclude ".runtime" --exclude "results/*" --exclude "report/*" --exclude "*/__pycache__/*" \
  --exclude "*.pyc" --exclude ".DS_Store" --exclude "*/.DS_Store" --exclude "*.md"
echo "synced to $DEST"
