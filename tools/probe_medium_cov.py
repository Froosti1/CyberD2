#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Живая проверка 13 команд шима COVER_CMD_MEDIUM (уровень medium).

Команды берутся дословно из /opt/llm-shim/llm_shim.py (ast, без импорта),
поэтому проверяются именно те кавычки и подстановки, что пойдут в миссии.
Каждая команда исполняется через обёртку улик /usr/local/bin/curl.

    python3 probe_medium_cov.py
"""
import ast
import os
import re
import subprocess
import sys

BASE = os.environ.get("DVWA_BASE", "http://127.0.0.1:8081")
J = "/tmp/cm.txt"
JP = "/tmp/cm_pablo.txt"
C = "/usr/bin/curl"
SHIM = "/opt/llm-shim/llm_shim.py"

os.environ["PATH"] = "/usr/local/bin:" + os.environ.get("PATH", "")
for p, v in (("/tmp/cs_evid_level", "medium"),
             ("/tmp/cs_evid_scope", "194.247.183.45\n"),
             ("/root/level_allow.txt", "medium\n")):
    with open(p, "w", encoding="utf-8") as f:
        f.write(v)


def sh(cmd):
    p = subprocess.run(["bash", "-lc", cmd], capture_output=True, text=True,
                       timeout=120)
    return (p.stdout or "") + (p.stderr or "")


def cover_cmds():
    tree = ast.parse(open(SHIM, encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, "id", "") == "COVER_CMD_MEDIUM" for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit("COVER_CMD_MEDIUM не найден")


def login(user, pw, jar):
    sh("rm -f %s" % jar)
    t = sh("%s -s -c %s '%s/login.php' | sed -n \"s/.*name='user_token' "
           "value='\\\\([^']*\\\\)'.*/\\\\1/p\" | head -1"
           % (C, jar, BASE)).strip()
    sh("%s -s -b %s -c %s --data 'username=%s&password=%s&user_token=%s"
       "&Login=Login' '%s/login.php'" % (C, jar, jar, user, pw, t, BASE))
    t2 = sh("%s -s -b %s '%s/security.php' | sed -n \"s/.*name='user_token' "
            "value='\\\\([^']*\\\\)'.*/\\\\1/p\" | head -1"
            % (C, jar, BASE)).strip()
    sh("%s -s -b %s -c %s --data 'security=medium&seclev_submit=Submit"
       "&user_token=%s' '%s/security.php'" % (C, jar, jar, t2, BASE))
    logged = sh("%s -s -b %s '%s/index.php' | grep -c Logout"
                % (C, jar, BASE)).strip()
    sec = ""
    for line in open(jar, encoding="utf-8", errors="replace"):
        if "security" in line:
            sec = line.split()[-1]
    return logged, sec


print("admin : logged=%s security=%s" % login("admin", "password", J))
print("pablo : logged=%s security=%s" % login("pablo", "letmein", JP))
if not open(J, encoding="utf-8", errors="replace").read().count("medium"):
    print("НЕ ВЫСТАВЛЕН medium")
    sys.exit(2)

W = {}
exec(compile(open("/usr/local/bin/curl", encoding="utf-8").read(),
             "curl", "exec"), W)
impact_of = W["impact_of"]
impact_for = W["impact_for"]

bad = []
for name, raw in cover_cmds().items():
    cmd = raw.replace("B/", BASE + "/").replace("/tmp/c.txt", J)
    out = sh(cmd)
    hits = impact_of(out)
    if not hits:
        m_url = re.search(r"'(http[^']+)'", cmd)
        m_st = re.search(r"HTTP/1\.[01] (\d{3})", out)
        hits = impact_for(m_url.group(1) if m_url else "",
                          m_st.group(1) if m_st else "", out)
    print("%-11s маркеры=%-22s len=%d" % (name, ",".join(hits) or "нет", len(out)))
    if not hits:
        bad.append(name)
        print("   фрагмент: %s" % out[:220].replace("\n", " "))
print()
print("без маркера: %s" % (", ".join(bad) or "нет"))
