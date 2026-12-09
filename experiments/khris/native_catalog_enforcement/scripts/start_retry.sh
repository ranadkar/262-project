#!/bin/sh
# Retry `gpuw start` every 90 s, up to N attempts (default 27; Stage 2: 120 ≈ 3 h), as KV5 did after
# InsufficientInstanceCapacity. Prints STARTED or GAVE_UP.
cd "$(dirname "$0")/.."
i=1
while [ $i -le ${ATTEMPTS:-27} ]; do
  echo "attempt $i $(date -u +%FT%TZ)"
  if GPUW_HOURS=${GPUW_HOURS:-9} scripts/gpuw start <instance-id> > /tmp/claude-501/kv6_start_try.txt 2>&1; then
    cat /tmp/claude-501/kv6_start_try.txt; echo "STARTED $(date -u +%FT%TZ)"; exit 0
  fi
  tail -1 /tmp/claude-501/kv6_start_try.txt
  i=$((i+1)); sleep 90
done
echo "GAVE_UP $(date -u +%FT%TZ)"
