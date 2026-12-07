#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""add_model_v49.py — регистрирует v49 в whitelist панели CyberStrike.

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

TAG = "glm-4.7-flash-ft:v49"
NAME = "GLM-4.7-Flash FT v49 (48 траекторий с report_vulnerability)"
WL = "/root/.config/cyberstrike/models.whitelist"
CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"

stamp = time.strftime("%Y%m%d-%H%M%S")

# 1) whitelist
src = open(WL, encoding="utf-8").read()
if TAG in src:
    print("whitelist: already")
else:
    shutil.copy2(WL, WL + ".bak-v49-" + stamp)
    if not src.endswith("\n"):
        src += "\n"
    src += "%s|%s|73728|8192\n" % (TAG, NAME)
    open(WL, "w", encoding="utf-8").write(src)
    print("whitelist: added")

# 2) jsonc
cfg = open(CFG, encoding="utf-8").read()
if TAG in cfg:
    print("jsonc: already")
else:
    shutil.copy2(CFG, CFG + ".bak-v49-" + stamp)
    anchor = '"glm-4.7-flash-ft:v48": {'
    i = cfg.find(anchor)
    if i < 0:
        print("jsonc: NO_ANCHOR")
        sys.exit(2)
    # конец блока v48 — первая закрывающая пара «      }» после якоря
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
    # проверка: вырезаем комментарии и парсим
    stripped = re.sub(r"^\s*//.*$", "", cfg, flags=re.M)
    try:
        json.loads(stripped)
        print("jsonc: added, JSON valid")
    except json.JSONDecodeError as exc:
        print("jsonc: INVALID %s" % exc)
        shutil.copy2(CFG + ".bak-v49-" + stamp, CFG)
        print("jsonc: restored from backup")
        sys.exit(4)
