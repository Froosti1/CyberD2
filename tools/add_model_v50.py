#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""add_model_v50.py — регистрирует v50 в whitelist панели CyberStrike.

Два места:
  /root/.config/cyberstrike/models.whitelist  — строки «тег|имя|ctx|out»
  /root/.config/cyberstrike/cyberstrike.jsonc — блок модели в "models"
Идемпотентно: повторный запуск ничего не меняет. Бэкапы рядом.
"""
import json
import re
import shutil
import sys
import time

TAG = "glm-4.7-flash-ft:v50"
NAME = "GLM-4.7-Flash FT v50 (91 траектория: high 48 + medium 43)"
WL = "/root/.config/cyberstrike/models.whitelist"
CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"
ANCHOR = '"glm-4.7-flash-ft:v49": {'

stamp = time.strftime("%Y%m%d-%H%M%S")

src = open(WL, encoding="utf-8").read()
if TAG in src:
    print("whitelist: already")
else:
    shutil.copy2(WL, WL + ".bak-v50-" + stamp)
    if not src.endswith("\n"):
        src += "\n"
    src += "%s|%s|73728|8192\n" % (TAG, NAME)
    open(WL, "w", encoding="utf-8").write(src)
    print("whitelist: added")

cfg = open(CFG, encoding="utf-8").read()
if TAG in cfg:
    print("jsonc: already")
else:
    shutil.copy2(CFG, CFG + ".bak-v50-" + stamp)
    i = cfg.find(ANCHOR)
    if i < 0:
        print("jsonc: NO_ANCHOR")
        sys.exit(2)
    j = cfg.find("\n      }", i)
    if j < 0:
        print("jsonc: NO_BLOCK_END")
        sys.exit(3)
    j += len("\n      }")
    block = (',\n      "%s": {\n'
             '        "name": "%s",\n'
             '        "limit": {\n'
             '          "context": 73728,\n'
             '          "output": 8192\n'
             '        }\n'
             '      }' % (TAG, NAME))
    cfg = cfg[:j] + block + cfg[j:]
    open(CFG, "w", encoding="utf-8").write(cfg)
    stripped = re.sub(r"^\s*//.*$", "", cfg, flags=re.M)
    try:
        json.loads(stripped)
        print("jsonc: added, JSON valid")
    except json.JSONDecodeError as exc:
        print("jsonc: INVALID %s" % exc)
        shutil.copy2(CFG + ".bak-v50-" + stamp, CFG)
        print("jsonc: restored from backup")
        sys.exit(4)
