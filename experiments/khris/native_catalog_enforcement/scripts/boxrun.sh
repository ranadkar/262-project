#!/bin/bash
# (Copied from KV5, unchanged but this comment.) Run a shell command on the box as `ubuntu` through the interactive SSM session (the student
# role allows only the default session document, so commands are piped in).
#   scripts/boxrun.sh <instance-id> '<command>' [seconds to wait for output, default 10]
# Long jobs: start them with nohup on the box and poll their log with short calls.
set -euo pipefail
id="$1"; cmd="$2"; wait="${3:-10}"
b64=$(printf '%s' "$cmd" | base64 | tr -d '\n')
{ printf 'echo %s | base64 -d | sudo -u ubuntu -i bash 2>&1; echo __BOXRUN_DONE__\n' "$b64"; sleep "$wait"; printf 'exit\n'; } \
  | aws ssm start-session --profile contragent --region us-west-2 --target "$id" 2>&1 \
  | sed -e '/^Starting session/d' -e '/Cannot perform start session: EOF/d' -e '/__BOXRUN_DONE__$/,$d' -e '/^\$ echo [A-Za-z0-9+\/=]* | base64/d'
