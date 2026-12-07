#!/usr/bin/env python3
"""Add a rotating single-mission run to the nightly cycle (low-load data).

At 04:30 the server is idle, so one mission per night gives a clean,
unconfounded data point. Rotation: xss -> idor -> ext -> xss -> ...
"""
from pathlib import Path

path = Path("/usr/local/sbin/nightly_cycle.sh")
src = path.read_text(encoding="utf-8")

block = '''
echo "## 5. Ночная миссия (низкая нагрузка, ротация)" >> "$OUT"
MDAY=$(date +%d)
ROT=$((10#$MDAY % 3))
case $ROT in
  0) MP=/root/m1_xss_lab.txt;   MHOST=127.0.0.1;           MNAME=xss;;
  1) MP=/root/m3_idor_lab.txt;  MHOST=127.0.0.1;           MNAME=idor;;
  2) MP=/root/m4_testaspnet.txt; MHOST=testaspnet.vulnweb.com; MNAME=ext;;
esac
bash /root/run_one.sh glm-4.7-flash-cyber:latest "$MP" "night-${MNAME}" 480 >> "$OUT" 2>&1
SID=$(awk -F= '/^SID=/{print $2}' "/root/one_night-${MNAME}.log" 2>/dev/null | tail -1)
if [ -n "$SID" ]; then
  python3 /root/mission_score_v3.py "$SID" --expect finding --host "$MHOST" \\
      --json "/root/evidence/night_${MNAME}_$(date +%Y%m%d).json" 2>&1 | tail -13 >> "$OUT"
fi
echo >> "$OUT"
'''

anchor = 'echo "## 5. Файлы"'
assert anchor in src, "anchor not found"
src = src.replace(anchor, block + anchor, 1)
path.with_suffix(".bak-20261128-night-mission").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(src, encoding="utf-8")
print("nightly mission rotation added")
