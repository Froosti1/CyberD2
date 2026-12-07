#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тесты дедупа на уровне данных (5 кейсов).

Кейсы:
  1. два отчёта модели по одному endpoint -> остаётся один (ранний);
  2. отчёт модели и строка шима -> остаётся отчёт модели;
  3. разные endpoint не затрагиваются;
  4. хвостовой слэш считается тем же endpoint;
  5. чужая сессия не затрагивается.
"""
import ast
import json
import os
import sqlite3
import sys
import tempfile

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
tree = ast.parse(src)
fn = [n for n in tree.body
      if isinstance(n, ast.FunctionDef) and n.name == "_dedupe_endpoint_rows"]
if not fn:
    print("НЕТ _dedupe_endpoint_rows")
    sys.exit(2)
code = ast.get_source_segment(src, fn[0])

tmp = tempfile.mkdtemp()
db = os.path.join(tmp, "cs.db")
con = sqlite3.connect(db)
con.execute("create table vulnerability (id text, session_id text,"
            " endpoint text, description text, position integer)")
rows = [
    ("v1", "ses_A", "/vulnerabilities/exec/", "модель", 1),
    ("v2", "ses_A", "/vulnerabilities/exec/", "модель", 2),
    ("v3", "ses_A", "/vulnerabilities/exec/", "Подтверждено уликой", 0),
    ("v4", "ses_A", "/vulnerabilities/fi", "модель", 3),
    ("v5", "ses_A", "/vulnerabilities/fi/", "модель", 4),
    ("v6", "ses_B", "/vulnerabilities/exec/", "другая сессия", 1),
]
con.executemany("insert into vulnerability values (?,?,?,?,?)", rows)
con.commit()
con.close()

LOGS = []
ns = {
    "sqlite3": sqlite3, "SHIM_DB": db,
    "_policy_log": lambda k, m="": LOGS.append((k, m)),
}
exec(compile(code, "dedupe", "exec"), ns)
dedupe = ns["_dedupe_endpoint_rows"]

removed = dedupe("ses_A")
con = sqlite3.connect(db)
left = con.execute("select id from vulnerability where session_id='ses_A'"
                   " order by id").fetchall()
other = con.execute("select count(*) from vulnerability"
                    " where session_id='ses_B'").fetchone()[0]
by_ep = dict(con.execute("select rtrim(endpoint,'/'), id from vulnerability"
                         " where session_id='ses_A'").fetchall())
con.close()

fails = []


def check(n, cond, msg):
    print("%s кейс %d: %s" % ("OK  " if cond else "FAIL", n, msg))
    if not cond:
        fails.append(n)


ids = [r[0] for r in left]
check(1, "v1" in ids and "v2" not in ids and "v3" not in ids,
      "из трёх строк exec остаётся отчёт модели (v1)")
check(2, "v1" in ids, "приоритет у отчёта модели, а не у строки шима")
check(3, len(ids) == 2, "два разных endpoint дают две строки")
check(4, by_ep.get("/vulnerabilities/fi") == "v4",
      "слэш не создаёт второй записи")
check(5, other == 1, "другая сессия не тронута")

print(json.dumps({"cases": 5, "removed": removed, "failed": fails,
                  "status": "OK" if not fails else "FAIL"}, ensure_ascii=False))
sys.exit(0 if not fails else 1)
