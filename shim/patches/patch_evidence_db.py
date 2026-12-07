#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч шима: gate_evidence_ids считает реальным любой req_ id, который есть
в таблице request. Раньше id признавались только из role=tool, поэтому в
режиме [[GENERIC-SCAN]] (модель не вызывает bash, улики приходят из прескана
в промпте) вторая и последующие регистрации блокировались как выдуманные.

Защита не ослабляется: выдуманного id в базе нет, он по-прежнему блокируется.
"""
import os
import py_compile
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

if "_db_req_exists" in src:
    print("SKIP: патч уже применён")
    sys.exit(0)

HELPER = '''
def _db_req_exists(rid):
    """Есть ли такой req_ id в базе панели (улика реально снята)."""
    if not rid:
        return False
    try:
        import sqlite3
        con = sqlite3.connect("file:%s?mode=ro" % CS_DB, uri=True, timeout=2)
        try:
            return bool(con.execute("select 1 from request where id=?",
                                    (str(rid),)).fetchone())
        finally:
            con.close()
    except Exception:
        return False


'''

anchor = "def gate_claim_matches_evidence(tool_calls, data):"
if anchor not in src:
    print("FAIL: нет якоря gate_claim_matches_evidence (сначала patch_claim_gate)")
    sys.exit(1)
src = src.replace(anchor, HELPER + anchor, 1)

old = "        good = [i for i in ids if i in real]\n"
new = ("        good = [i for i in ids if i in real or _db_req_exists(i)]\n")
if old not in src:
    print("FAIL: не найдена строка good = [i for i in ids if i in real]")
    sys.exit(1)
src = src.replace(old, new, 1)

old2 = "        bad = [i for i in ids if i not in real]\n"
new2 = "        bad = [i for i in ids if i not in good]\n"
if old2 not in src:
    print("FAIL: не найдена строка bad")
    sys.exit(1)
src = src.replace(old2, new2, 1)

bak = SRC + ".bak-evidb-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
open(SRC, "w", encoding="utf-8").write(src)
try:
    py_compile.compile(SRC, doraise=True)
except Exception as exc:  # noqa: BLE001
    shutil.copy2(bak, SRC)
    print("FAIL: py_compile:", exc)
    sys.exit(1)
print("OK: патч применён, бэкап", os.path.basename(bak))
