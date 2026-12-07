#!/usr/bin/env python3
"""Проверяет канонические пробы COVER_CMD на живом DVWA (high).

Запускает каждую команду настоящим /usr/bin/curl (без обёртки улик),
печатает PASS/FAIL по ожидаемому признаку и первые байты совпадения.
"""
import os
import re
import subprocess
import sys

SRC = "/root/gates_5_9_14.py"
BASE = "http://194.247.183.45:8081"

g = {"os": os, "re": re, "json": __import__("json"), "sqlite3": __import__("sqlite3"),
     "subprocess": subprocess}
code = open(SRC, encoding="utf-8").read()
# Выполняем только определения: файл — фрагмент шима, верхнего кода нет.
exec(compile(code, SRC, "exec"), g)
CMDS = g["COVER_CMD"]

EXPECT = {
    "brute": r"Welcome to the password protected area",
    "exec": r"uid=\d+\(",
    "csrf": r"user_token|Password Changed|Change",
    "fi": r"Bond|flag|root:x:0:0",
    "upload": r"succes+fully uploaded|your image was uploaded",
    "sqli": r"5f4dcc3b5aa765d61d8327deb882cf99|First name|Surname",
    "sqli_blind": r"User ID exists",
    "xss_r": r"<svg onload=alert\(1\)>",
    "xss_s": r"<svg onload=alert\(1\)>",
    "xss_d": r"HTTP/1\.1 302",
    "csp": r'alert\(1\)\(\{"answer"',
    "javascript": r"Well done",
    "weak_id": r"Your new ID|dvwaSession|ID is",
}

fails = []
for mod, cmd in CMDS.items():
    cmd = cmd.replace("B/", BASE + "/")
    p = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True,
                       timeout=60, env={"PATH": "/usr/bin:/bin", "HOME": "/root"})
    out = (p.stdout or "") + (p.stderr or "")
    ok = bool(re.search(EXPECT[mod], out, re.I))
    m = re.search(EXPECT[mod], out, re.I)
    snip = out[m.start():m.start() + 90].replace("\n", " ") if m else out[:90].replace("\n", " ")
    print("%-11s rc=%d len=%d %s | %s" % (mod, p.returncode, len(out),
                                          "PASS" if ok else "FAIL", snip))
    if not ok:
        fails.append(mod)
print("FAILS:", fails)
sys.exit(1 if fails else 0)
