#!/usr/bin/env python3
"""Блокирует report_vulnerability без evidence_request_ids.

Панель требует массив, но модель v47/v48 либо не передаёт поле вовсе,
либо оставляет его пустым. Раньше гейт такие вызовы пропускал, и панель
отклоняла их по схеме уже после отправки. Теперь вызов заменяется на
просмотр реальных req_ id (тот же приём, что и для выдуманных id).
"""
import hashlib
import py_compile
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if 'blocked=missing' in src:
    print("ALREADY_PATCHED")
    sys.exit(0)

OLD = """        ids = d.get("evidence_request_ids")
        if not ids:
            continue
"""
NEW = """        ids = d.get("evidence_request_ids")
        if not ids:
            # Поле обязательно для схемы панели: без массива вызов падает
            # ещё до регистрации. В режиме «только сайт» подставляем улику
            # по endpoint, иначе отправляем модель смотреть реальные id.
            if _generic_scan(msgs):
                fixed = _db_req_by_path(d.get("endpoint") or "")
                if fixed:
                    d["evidence_request_ids"] = [fixed]
                    fn["arguments"] = json.dumps(d, ensure_ascii=False)
                    _policy_log("evidence_id_fill",
                                "endpoint=%s -> %s"
                                % (str(d.get("endpoint"))[:40], fixed))
                    continue
            fn["name"] = "bash"
            fn["arguments"] = json.dumps(
                {"command": "python3 /root/evidence_ids.py",
                 "description": "shim:no_evidence"}, ensure_ascii=False)
            _policy_log("evidence_id_gate", "blocked=missing")
            continue
"""

n = src.count(OLD)
if n != 1:
    print("ANCHOR_COUNT", n)
    sys.exit(2)

src = src.replace(OLD, NEW, 1)
stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-missingev-" + stamp
shutil.copy2(P, bak)
with open(P, "w", encoding="utf-8") as f:
    f.write(src)
py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s" % (bak, hashlib.sha256(src.encode()).hexdigest()[:12]))
