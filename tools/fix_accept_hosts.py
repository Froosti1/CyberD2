#!/usr/bin/env python3
"""Fix accept_model.sh: per-mission scope host in run3 calls."""
from pathlib import Path

path = Path("/root/accept_model.sh")
src = path.read_text(encoding="utf-8")

# run3 gets a 5th arg: host
src = src.replace(
    'run3() {\n  local tag="$1" prompt="$2" expect="$3" tmo="$4"',
    'run3() {\n  local tag="$1" prompt="$2" expect="$3" tmo="$4" host="$5"',
    1,
)
src = src.replace(
    'python3 /root/mission_score_v3.py "$sid" --expect "$expect" \\\n          --host 127.0.0.1 --json "/root/evidence/${L}_${tag}${i}.json" 2>&1 \\\n          | grep -oE \'Выполнено [0-9]+ из 8\' | head -1)\n      python3 /root/mission_score_v3.py "$sid" --expect "$expect" \\\n          --host 127.0.0.1 --json "/root/evidence/${L}_${tag}${i}.json" 2>&1 \\\n          | tail -13 | tee -a "$LOG"',
    'python3 /root/mission_score_v3.py "$sid" --expect "$expect" \\\n          --host "$host" --json "/root/evidence/${L}_${tag}${i}.json" 2>&1 \\\n          | grep -oE \'Выполнено [0-9]+ из 8\' | head -1)\n      python3 /root/mission_score_v3.py "$sid" --expect "$expect" \\\n          --host "$host" --json "/root/evidence/${L}_${tag}${i}.json" 2>&1 \\\n          | tail -13 | tee -a "$LOG"',
    1,
)
src = src.replace(
    'run3 "${L}-xss" /root/m1_xss_lab.txt finding 420',
    'run3 "${L}-xss" /root/m1_xss_lab.txt finding 420 127.0.0.1',
    1,
)
src = src.replace(
    'run3 "${L}-idor" /root/m3_idor_lab.txt finding 360',
    'run3 "${L}-idor" /root/m3_idor_lab.txt finding 360 127.0.0.1',
    1,
)
src = src.replace(
    'run3 "${L}-ext" /root/m4_testaspnet.txt finding 480',
    'run3 "${L}-ext" /root/m4_testaspnet.txt finding 480 testaspnet.vulnweb.com',
    1,
)
path.with_suffix(".bak-20261128-host").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(src, encoding="utf-8")
print("hosts patched per mission")
