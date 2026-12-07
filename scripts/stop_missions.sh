#!/bin/bash
# Stop mission runners by PID.
# pkill -f is unusable here: the pattern appears in the caller's own command
# line, so pkill kills the shell that runs it (this happened twice). The awk
# patterns below use [.] so that they do not match their own command line.
set -u

for _round in 1 2 3; do
  pids=$(ps -eo pid=,args= | awk '$0 ~ /run_one[.]sh|run_missions[.]sh|mission_run[.]sh/ {print $1}')
  [ -z "$pids" ] && break
  for pid in $pids; do
    kill -9 "$pid" 2>/dev/null
  done
  sleep 1
done

left=$(ps -eo pid=,args= | awk '$0 ~ /run_one[.]sh|run_missions[.]sh|mission_run[.]sh/' | wc -l)
echo "LEFT=$left"
ps -eo etime=,args= | awk '$0 ~ /run_one[.]sh|run_missions[.]sh/' | cut -c1-90 | head -5
