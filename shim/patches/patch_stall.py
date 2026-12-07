#!/usr/bin/env python3
"""Patch mission_run.sh: stall wait configurable via STALL_WAIT env."""
from pathlib import Path

path = Path("/root/mission_run.sh")
src = path.read_text(encoding="utf-8")
old = "sleep 15"
new = "sleep ${STALL_WAIT:-15}"
assert old in src
src = src.replace(old, new, 1)
path.with_suffix(".bak-20261130-stall").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(src, encoding="utf-8")
print("stall wait configurable")
