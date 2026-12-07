#!/bin/bash
# kill_tag.sh <tag> — остановить run_one/mission_run конкретной миссии.
# Себя не убивает: в cmdline скрипта нет слов run_one/mission_run.
set -u
tag="${1:?usage: kill_tag.sh <tag>}"
me=$$
ps -eo pid,args --no-headers | while read -r pid args; do
  [ "$pid" = "$me" ] && continue
  case "$args" in
    *"$tag"*)
      case "$args" in
        *run_one.sh*|*mission_run.sh*)
          echo "kill $pid: $args"
          kill "$pid" 2>/dev/null
          ;;
      esac
      ;;
  esac
done
sleep 2
echo "left: $(ps -eo args --no-headers | grep -c '[r]un_one.sh')"
