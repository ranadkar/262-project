#!/bin/sh
# Mac side: pull the box's results and chain log from S3 into results/.
set -e
cd "$(dirname "$0")/.."
B=s3://contragent-kv-research-<aws-account>/users/khris/rv3
aws s3 sync $B/results results --profile contragent --only-show-errors --exclude "analysis/*"
aws s3 cp $B/rv3_chain.log results/rv3_chain.log --profile contragent --only-show-errors || true
echo pulled
