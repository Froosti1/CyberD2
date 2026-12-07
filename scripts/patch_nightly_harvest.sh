#!/bin/bash
# Add harvester section to the nightly cycle (idempotent).
set -e
N=/usr/local/sbin/nightly_cycle.sh
cp -a "$N" "$N.bak-20261127-harvest"

if grep -q 'HARVEST' "$N"; then
  echo "already patched"
else
  python3 - "$N" <<'PYEOF'
import sys
path = sys.argv[1]
src = open(path, encoding="utf-8").read()
anchor = 'echo "## 4. Файлы"'
add = ('echo "## 4. Реплей-харвест (карантин, без обучения)" >> "$OUT"\n'
       'python3 /usr/local/sbin/harvest_replays_nightly.py >> "$OUT" 2>&1\n'
       'echo >> "$OUT"\n'
       'echo "## 5. Файлы"')
assert anchor in src, "anchor not found"
open(path, "w", encoding="utf-8").write(src.replace(anchor, add, 1))
print("patched")
PYEOF
fi
grep -n 'HARVEST\|Реплей' "$N" | head -3
