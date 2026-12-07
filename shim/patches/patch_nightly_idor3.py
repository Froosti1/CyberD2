#!/usr/bin/env python3
"""Extend the nightly mission loop: xss x1 + idor x3 + ext x1.
IDOR has the best clean-run yield (8/8 median), boosting the harvest rate."""
from pathlib import Path

path = Path("/usr/local/sbin/nightly_cycle.sh")
src = path.read_text(encoding="utf-8")

old = '''for MS in "xss:/root/m1_xss_lab.txt:127.0.0.1" "idor:/root/m3_idor_lab.txt:127.0.0.1" "ext:/root/m4_testaspnet.txt:testaspnet.vulnweb.com"; do'''
new = '''for MS in "xss:/root/m1_xss_lab.txt:127.0.0.1" "idor1:/root/m3_idor_lab.txt:127.0.0.1" "idor2:/root/m3_idor_lab.txt:127.0.0.1" "idor3:/root/m3_idor_lab.txt:127.0.0.1" "ext:/root/m4_testaspnet.txt:testaspnet.vulnweb.com"; do'''
assert old in src, "loop line not found"
src = src.replace(old, new, 1)
path.with_suffix(".bak-20261129-idor3").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(src, encoding="utf-8")
print("nightly: xss x1 + idor x3 + ext x1")
