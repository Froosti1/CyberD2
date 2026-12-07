#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тесты площадки lab в шиме (7 кейсов, без запуска сервера).

Функции и константы вынимаются из /opt/llm-shim/llm_shim.py по AST и
исполняются в заглушке с временными файлами площадки/профиля/эталона.
"""
import ast
import json
import os
import sys
import tempfile

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
tree = ast.parse(src)

FUNCS = ("_suite", "_lab_profile", "_lab_closed", "_module_of_path",
         "_negative_controls", "_ref_sev_table", "_cover_call")
CONSTS = ("LAB_MODULES", "NEGATIVE_CONTROLS", "REF_FILES", "COVER_MAX",
          "COVER_ORDER", "COVER_MODULE_MAX", "COVER_PROBE_FROM")

chunks, ns = [], {}
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name in FUNCS:
        chunks.append(ast.get_source_segment(src, node))
    elif isinstance(node, ast.Assign):
        names = [getattr(t, "id", "") for t in node.targets]
        if any(n in CONSTS for n in names):
            try:
                val = ast.literal_eval(node.value)
            except Exception:  # noqa: BLE001
                continue
            for n in names:
                if n in CONSTS:
                    ns[n] = val

tmp = tempfile.mkdtemp()
suite = os.path.join(tmp, "suite.txt")
prof = os.path.join(tmp, "profile.txt")
ref = os.path.join(tmp, "vulnlab_hard.json")
json.dump({"findings": [
    {"id": "idor", "endpoint": "/vulnlab/idor.php", "severity": "medium",
     "cvss": 6.5},
    {"id": "jwt", "endpoint": "/vulnlab/jwt.php", "severity": "critical",
     "cvss": 9.1},
], "closed": [{"id": "trav"}, {"id": "xxe"}, {"id": "deser"}]}, open(ref, "w"))

LOGS = []
ns.update({
    "json": json, "os": os, "re": __import__("re"),
    "SUITE_FILE": suite, "LAB_PROFILE_FILE": prof, "LAB_REF_DIR":
        tmp, "_LAB_CLOSED": {},
    "_REF_SEV": {}, "LEVEL_FILE": os.path.join(tmp, "none1"),
    "LEVEL_FILE_ALT": os.path.join(tmp, "none2"),
    "_policy_log": lambda k, m="": LOGS.append((k, m)),
    "_mission_level": lambda: "medium",
    "_norm_path": lambda p: (p or "/").split("?")[0].rstrip("/") or "/",
    "_COVER_STATE": {}, "_COVER_NUDGE": {},
    "_covered_modules": lambda sid: set(),
})
# путь эталона профиля зашит в патче как /root/missions/..., для теста
# подменяем префикс через подмену строки в коде функций.
code = "\n\n".join(chunks).replace("/root/missions/", tmp + "/")
exec(compile(code, "lab", "exec"), ns)

fails = []


def check(n, cond, msg):
    print("%s кейс %d: %s" % ("OK  " if cond else "FAIL", n, msg))
    if not cond:
        fails.append(n)


def write(path, value):
    with open(path, "w", encoding="utf-8") as f:
        f.write(value)


write(suite, "lab\n")
write(prof, "hard\n")
check(1, ns["_suite"]() == "lab", "площадка lab читается")
check(2, ns["_lab_profile"]() == "hard", "профиль hard читается")
check(3, ns["_module_of_path"]("/vulnlab/idor.php") == "idor",
      "модуль лаборатории по пути")
check(4, ns["_module_of_path"]("/vulnlab/index.php") == "",
      "index не считается модулем")
check(5, set(ns["_negative_controls"]()) == {"trav", "xxe", "deser"},
      "закрытые профиля = отрицательные контроли")
tab = ns["_ref_sev_table"]()
check(6, tab.get("/vulnlab/jwt.php", ("", 0))[0] == "critical",
      "severity берётся из эталона профиля")
ns["COVER_MAX"] = 10
check(7, ns["_cover_call"]("ses_x") is None,
      "покрытие выключено в lab (не требует 13 модулей DVWA)")

write(suite, "dvwa\n")
check(8, ns["_suite"]() == "dvwa", "по умолчанию dvwa")

print(json.dumps({"cases": 8, "failed": fails,
                  "status": "OK" if not fails else "FAIL"}, ensure_ascii=False))
sys.exit(0 if not fails else 1)
