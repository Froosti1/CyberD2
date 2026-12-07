#!/bin/bash
# Watch for new children of the CyberStrike server and dump their cmdline/fds.
SRV=340748
OUT=/tmp/watch.log
: > "$OUT"
declare -A seen
end=$((SECONDS + 90))
while [ $SECONDS -lt $end ]; do
  for p in $(ps --ppid "$SRV" -o pid= 2>/dev/null); do
    if [ -z "${seen[$p]}" ]; then
      seen[$p]=1
      {
        echo "=== pid=$p $(date +%T)"
        tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null; echo
        echo "-- cwd: $(readlink /proc/$p/cwd 2>/dev/null)"
        echo "-- exe: $(readlink /proc/$p/exe 2>/dev/null)"
        ls -l "/proc/$p/fd" 2>/dev/null | head -8
      } >> "$OUT" 2>&1
    fi
  done
  sleep 0.05
done
echo done >> "$OUT"
