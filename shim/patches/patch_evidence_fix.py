#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч: в режиме [[GENERIC-SCAN]] гейт улик исправляет выдуманный req_ id.

Модель получает готовый payload, но копирует id неточно (пишет VULN-002 или
придумывает req_...). Гейт блокировал вызов. Теперь при неверном id шим ищет
реальную улику по endpoint находки в базе панели и подставляет её.
Выдуманный endpoint по-прежнему отсекает gate_claim_matches_evidence.
"""
import hashlib
import py_compile
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

if "_db_req_by_path" in src:
    print("SKIP: патч уже применён")
    sys.exit(0)

HELPER = '''
def _db_req_by_path(path):
    """Последняя улика с таким путём (для подстановки реального req_ id)."""
    p = _norm_path(path)
    if p == "/":
        return None
    try:
        import sqlite3
        con = sqlite3.connect("file:%s?mode=ro" % CS_DB, uri=True, timeout=2)
        try:
            row = con.execute(
                "select id from request where normalized_path=? or normalized_path=? "
                "order by time_created desc limit 1",
                (p, p.rstrip("/") or "/")).fetchone()
            return row[0] if row else None
        finally:
            con.close()
    except Exception:
        return None


'''
anchor = "def gate_evidence_ids(tool_calls, data):"
if anchor not in src:
    print("FAIL: нет gate_evidence_ids")
    sys.exit(1)
src = src.replace(anchor, HELPER + anchor, 1)

OLD = '''        if good:
            d["evidence_request_ids"] = good
            fn["arguments"] = json.dumps(d, ensure_ascii=False)
            _policy_log("evidence_id_gate",
                        "trimmed=%d kept=%d" % (len(bad), len(good)))
            continue'''
NEW = '''        if good:
            d["evidence_request_ids"] = good
            fn["arguments"] = json.dumps(d, ensure_ascii=False)
            _policy_log("evidence_id_gate",
                        "trimmed=%d kept=%d" % (len(bad), len(good)))
            continue
        # режим «только сайт»: модель часто искажает id — берём улику по endpoint
        if _generic_scan(msgs):
            fixed = _db_req_by_path(d.get("endpoint") or "")
            if fixed:
                d["evidence_request_ids"] = [fixed]
                fn["arguments"] = json.dumps(d, ensure_ascii=False)
                _policy_log("evidence_id_fix",
                            "endpoint=%s -> %s" % (str(d.get("endpoint"))[:40], fixed))
                continue'''
if OLD not in src:
    print("FAIL: не найден блок good/bad")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)

bak = SRC + ".bak-evfix-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
open(SRC, "w", encoding="utf-8").write(src)
try:
    py_compile.compile(SRC, doraise=True)
except Exception as exc:  # noqa: BLE001
    shutil.copy2(bak, SRC)
    print("FAIL: py_compile:", exc)
    sys.exit(1)
print("OK: патч применён, бэкап", bak.split("/")[-1],
      "sha", hashlib.sha256(open(SRC, "rb").read()).hexdigest()[:12])
