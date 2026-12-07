#!/usr/bin/env python3
"""Step 3: nightly runs all THREE missions each night + per-mission classifier."""
from pathlib import Path

path = Path("/usr/local/sbin/nightly_cycle.sh")
src = path.read_text(encoding="utf-8")

start = src.index('echo "## 5. Ночная миссия')
end = src.index('echo "## 5. Файлы"')

new_block = '''echo "## 5. Ночные миссии (низкая нагрузка, 3 шт. + классификатор)" >> "$OUT"
for MS in "xss:/root/m1_xss_lab.txt:127.0.0.1" "idor:/root/m3_idor_lab.txt:127.0.0.1" "ext:/root/m4_testaspnet.txt:testaspnet.vulnweb.com"; do
  MNAME="${MS%%:*}"; REST="${MS#*:}"; MP="${REST%%:*}"; MHOST="${REST#*:}"
  bash /root/run_one.sh glm-4.7-flash-cyber:latest "$MP" "night-${MNAME}" 480 >> "$OUT" 2>&1
  SID=$(awk -F= '/^SID=/{print $2}' "/root/one_night-${MNAME}.log" 2>/dev/null | tail -1)
  if [ -n "$SID" ]; then
    python3 /root/mission_score_v3.py "$SID" --expect finding --host "$MHOST" \\
        --json "/root/evidence/night_${MNAME}_$(date +%Y%m%d).json" 2>&1 | tail -13 >> "$OUT"
    python3 /root/classify_night_report.py "$SID" >> "$OUT" 2>&1 || true
  else
    echo "night-${MNAME}: нет сессии" >> "$OUT"
  fi
  echo >> "$OUT"
done

'''

src = src[:start] + new_block + src[end:].replace('echo "## 5. Файлы"', 'echo "## 6. Файлы"', 1)
path.with_suffix(".bak-20261128-3missions").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(src, encoding="utf-8")
print("nightly: 3 missions per night + per-mission classifier")
