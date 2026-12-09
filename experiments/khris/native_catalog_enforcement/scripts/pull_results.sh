#!/bin/sh
# Pull the box's results from S3 (Mac side): Stage 1 cells -> results/cells/, the rest -> results/box/.
set -e
cd "$(dirname "$0")/.."
B=s3://contragent-kv-research-<aws-account>/users/khris/kv6
P="--profile ${AWS_PROFILE_NAME:-contragent} --only-show-errors"
mkdir -p results/cells results/box
aws s3 sync $B/results/stage1 results/cells $P
aws s3 sync $B/results results/box $P --exclude "stage1/*"
aws s3 cp $B/chain_stage1.log results/box/ $P
echo pulled
