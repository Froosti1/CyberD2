#!/bin/bash
# Compact report of the v29 verification: benchmark line and mission points.
set -u
cd /root || exit 1

echo "=== status ==="
ls -la verify_v29.done verify_v29.fail 2>/dev/null | awk '{print $6, $7, $8, $9}'
echo "running: $(ps -eo args | grep -c '[b]ench_frozen\|[r]un_one.sh')"

echo "=== benchmark ==="
grep -aE '^== glm' /root/verify_v29.log 2>/dev/null | tail -2

echo "=== missions ==="
for NAME in xss sqli idor; do
  F="/root/evidence/score_v29_$NAME.json"
  if [ -f "$F" ]; then
    python3 - "$NAME" "$F" <<'PY'
import json, sys
name, path = sys.argv[1], sys.argv[2]
d = json.load(open(path, encoding="utf-8"))
print("%-5s %+4d баллов, выполнено %d/%d" %
      (name, d["points"], d["passed"], len(d["checks"])))
for c in d["checks"]:
    if not c["ok"]:
        print("      провал:", c["check"], "|", c["detail"])
PY
  else
    echo "$NAME: нет результата"
  fi
done
