#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Маркеры воздействия для /vulnlab/ в обёртке улик.

Лаборатория печатает VULNLAB_HIT:<модуль> только при реальном срабатывании
уязвимости. Обёртка превращает эту строку в impact=vulnlab_<модуль>, чтобы:
  * улика получала машинный признак воздействия (гейт CLAIM_NO_IMPACT);
  * в журнале и спуле был виден конкретный модуль;
  * DVWA-пути не затрагивались — правило срабатывает только на эту строку.

Правило добавляется в impact_for(url, status, body), через которую идут и
spool(), и печать [IMPACT ...].
"""
import ast
import shutil
import sys
import time

PATH = "/usr/local/bin/curl"
src = open(PATH, encoding="utf-8").read()

if "VULNLAB_HIT" in src:
    print("уже пропатчено")
    sys.exit(0)

old = "    names = impact_of(body)\n"
if src.count(old) != 1:
    print("НЕ НАЙДЕН anchor impact_of: %d" % src.count(old), file=sys.stderr)
    sys.exit(2)

new = ("    names = impact_of(body)\n"
       "    # Учебная лаборатория /vulnlab/: единый маркер VULNLAB_HIT:<модуль>.\n"
       "    for _m in re.finditer(r\"VULNLAB_HIT:([a-z0-9_]+)\", body or \"\",\n"
       "                          re.I):\n"
       "        _name = \"vulnlab_\" + _m.group(1).lower()\n"
       "        if _name not in names:\n"
       "            names.append(_name)\n")
src = src.replace(old, new, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-vulnlab-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-vulnlab-" + stamp)
