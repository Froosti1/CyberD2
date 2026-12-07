#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lab_prep.py — подготовка миссии по /vulnlab/.

Ставит профиль сложности, переключает площадку шима на lab, пишет scope и
сессию для обёртки улик. DVWA-сессия не нужна: приложение /vulnlab/ не
требует входа, но cookie-jar /tmp/c.txt остаётся пустым и рабочим.

    python3 lab_prep.py [easy|medium|hard]
"""
import os
import subprocess
import sys

PROFILE = (sys.argv[1] if len(sys.argv) > 1 else "easy").lower()
if PROFILE not in ("easy", "medium", "hard"):
    print("профиль: easy|medium|hard")
    sys.exit(2)

subprocess.run(["docker", "exec", "intelligent_ardinghelli", "sh", "-c",
                "echo %s > /opt/vulnlab/profile.txt" % PROFILE], check=False)

for path, val in (("/root/suite_allow.txt", "lab\n"),
                  ("/root/vulnlab_profile.txt", PROFILE + "\n"),
                  ("/tmp/cs_evid_scope", "194.247.183.45\n"),
                  ("/tmp/cs_evid_session", "lab\n")):
    with open(path, "w", encoding="utf-8") as f:
        f.write(val)

open("/tmp/c.txt", "a").close()
print("profile=%s suite=lab" % PROFILE)
r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
                    "http://194.247.183.45:8081/vulnlab/index.php"],
                   capture_output=True, text=True)
print("index=%s" % r.stdout.strip())
