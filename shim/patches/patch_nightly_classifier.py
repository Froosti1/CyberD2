#!/usr/bin/env python3
"""Step 8: integrate the glm47 aug+guard classifier into the nightly cycle —
after the night mission, classify its report; alert on false closures."""
from pathlib import Path

path = Path("/usr/local/sbin/nightly_cycle.sh")
src = path.read_text(encoding="utf-8")

block = '''
echo "## 6. Классификатор отчёта (glm47 aug + стоп-сигнал)" >> "$OUT"
if [ -n "${SID:-}" ]; then
  python3 /root/classify_night_report.py "$SID" >> "$OUT" 2>&1 || true
fi
echo >> "$OUT"
'''

anchor = 'echo "## 5. Файлы"'
assert anchor in src, "anchor not found"
src = src.replace(anchor, block + anchor, 1)
path.with_suffix(".bak-20261128-classifier").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(src, encoding="utf-8")
print("classifier section added")
