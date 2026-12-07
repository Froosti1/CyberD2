#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Приёмка: scope берётся из /tmp, при его отсутствии — из /root."""
import os
import runpy
import sys

TMP = "/tmp/cs_evid_scope"
ROOT = "/root/scope_allow.txt"
W = runpy.run_path("/usr/local/bin/curl", run_name="evid_scope_test")
in_scope = W["in_scope"]

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-46s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


bak_tmp = open(TMP).read() if os.path.exists(TMP) else None
bak_root = open(ROOT).read() if os.path.exists(ROOT) else None

try:
    open(TMP, "w").write("194.247.183.45\n")
    open(ROOT, "w").write("194.247.183.45\n")
    check("tmp есть: стенд в scope", in_scope("194.247.183.45"), True)
    check("tmp есть: чужой хост вне scope", in_scope("example.org"), False)

    os.unlink(TMP)
    check("tmp нет: работает /root", in_scope("194.247.183.45"), True)

    open(ROOT, "w").write("example.org\n")
    check("оба заданы: чужой из /root", in_scope("example.org"), True)
    check("старый хост больше не в scope",
          in_scope("194.247.183.45"), False)

    open(TMP, "w").write("10.0.0.5\n")
    check("tmp приоритетнее /root", in_scope("10.0.0.5"), True)
    check("tmp приоритет: /root игнорируется", in_scope("example.org"), False)
finally:
    if bak_tmp is not None:
        open(TMP, "w").write(bak_tmp)
    elif os.path.exists(TMP):
        os.unlink(TMP)
    if bak_root is not None:
        open(ROOT, "w").write(bak_root)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
