#!/bin/bash
# Re-score all existing ext sessions with the correct scope host.
set -u
LOG=/root/rescore_ext.log
: > "$LOG"

for tag in v26series ext; do :; done

# collect ext sids from all recent logs
sids=""
for f in /root/one_ext1.log /root/one_ext2.log /root/one_ext3.log \
         /root/one_v26series-ext1.log /root/one_v26series-ext2.log /root/one_v26series-ext3.log \
         /root/one_ext-verify.log /root/one_idor-retest3.log; do
  [ -f "$f" ] || continue
  s=$(awk -F= '/^SID=/{print $2}' "$f" 2>/dev/null | tail -1)
  [ -n "$s" ] && sids="$sids $s"
done
sids=$(echo "$sids" | tr ' ' '\n' | sort -u | tr '\n' ' ')

for sid in $sids; do
  echo "=== $sid ===" | tee -a "$LOG"
  python3 /root/mission_score_v3.py "$sid" --expect finding \
    --host testaspnet.vulnweb.com --json "/root/evidence/rescore_${sid}.json" 2>&1 \
    | grep -E 'Выполнено|Итог' | tee -a "$LOG"
done
