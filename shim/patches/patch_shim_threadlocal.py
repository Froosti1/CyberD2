#!/usr/bin/env python3
"""Make per-request state thread-local.

ThreadingHTTPServer handles overlapping requests (agent turn, title generation,
subagent turns). A module-level fuse/strip flag leaks between them: one request
trips the fuse, the next blocks its first registration, and the model loops.
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "_TL" in src:
    print("already patched")
    sys.exit(0)

if "\nimport threading\n" not in src:
    src = src.replace("import sys\n", "import sys\nimport threading\n", 1)

HELPERS = '''
_TL = threading.local()


def _fuse_used():
    return bool(getattr(_TL, "fuse", False))


def _fuse_set(value):
    _TL.fuse = bool(value)


def _strip_on():
    return bool(getattr(_TL, "strip", False))


def _strip_set(value):
    _TL.strip = bool(value)
'''

MARK = "_STRIP_ACTIVE = [False]"
if MARK not in src:
    print("strip state marker missing")
    sys.exit(1)
src = src.replace(MARK, HELPERS.strip("\n"), 1)

pairs = [
    ("    _STRIP_ACTIVE[0] = True\n    data.pop(\"tools\", None)",
     "    _strip_set(True)\n    data.pop(\"tools\", None)"),
    ("        _STRIP_ACTIVE[0] = False\n", "        _strip_set(False)\n"),
    ("if _list and _STRIP_ACTIVE[0]:", "if _list and _strip_on():"),
    ("elif _STRIP_ACTIVE[0]:", "elif _strip_on():"),
    ("                        _STRIP_ACTIVE[0] = True\n", "                        _strip_set(True)\n"),
    ("            _FUSE_STATE.used = True\n", "            _fuse_set(True)\n"),
    ("            if _FUSE_STATE.used:\n", "            if _fuse_used():\n"),
    ("            _FUSE_STATE.used = True\n", "            _fuse_set(True)\n"),
    ("        _FUSE_STATE.used = False\n", "        _fuse_set(False)\n"),
]
for old, new in pairs:
    if old in src:
        src = src.replace(old, new, 1)

left = [ln for ln in src.splitlines()
        if ("_FUSE_STATE" in ln and "SimpleNamespace" not in ln)
        or "_STRIP_ACTIVE" in ln]
if left:
    print("leftover state lines:", left[:5])
    sys.exit(1)

shutil.copy2(P, P + ".bak-threadlocal-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched10")
