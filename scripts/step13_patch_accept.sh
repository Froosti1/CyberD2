#!/bin/bash
# Step 13: replace the regex probe in accept_model.sh with the 12-case probe.
set -e
A=/root/accept_model.sh
cp -a "$A" "$A.bak-20261124-probe12"

OLD='echo "=== 1. boolean probe ===" | tee -a "$LOG"
cd /root \&\& timeout 600 python3 boolean_probe.py "$M" 2>&1 | tail -8 | tee -a "$LOG"'
if grep -qF 'boolean probe' "$A"; then
  python3 - "$A" <<'PYEOF'
import sys
path = sys.argv[1]
src = open(path, encoding="utf-8").read()
old = ('echo "=== 1. boolean probe ===" | tee -a "$LOG"\n'
       'cd /root && timeout 600 python3 boolean_probe.py "$M" 2>&1 | tail -8 | tee -a "$LOG"')
new = ('echo "=== 1. judgment probe (12 cases, draft) ===" | tee -a "$LOG"\n'
       'cd /root && timeout 1800 python3 probe12_graded.py "$M" 2>&1 | tail -12 | tee -a "$LOG"')
assert old in src, "old probe block not found"
open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
print("patched")
PYEOF
else
  echo "already patched or block not found"
fi
grep -n 'judgment probe\|boolean_probe' "$A" | head -4
