#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_render_toolcalls.py — чинит render_and_mask в train_qlora.py.

Проблема: тренер восстанавливал блок вызова вручную
    "<tool_call>" + name + "<arg_key>k</arg_key><arg_value>%s</arg_value>"
и для списков/словарей строка не совпадала с тем, что рендерит шаблон
(там JSON). В итоге вызовы report_vulnerability с evidence_request_ids
попадали в текст, но НЕ в loss: модель никогда не училась их писать.

Решение: супервизировать все блоки <tool_call>...</tool_call> из уже
отрендеренного текста, в порядке появления. Это не зависит от типов
аргументов и совпадает с шаблоном по определению.
"""
import hashlib
import py_compile
import re
import shutil
import sys
import time

P = "/root/train_qlora.py"
OLD = '''        for tc in (m.get("tool_calls") or []):
            block = "<tool_call>" + tc.get("name", "")
            for k, v in (tc.get("arguments") or {}).items():
                block += "<arg_key>%s</arg_key><arg_value>%s</arg_value>" % (k, v)
            block += "</tool_call>"
            j = text.find(block, cursor)
            if j >= 0:
                spans.append((j, j + len(block)))
                cursor = j + len(block)
'''
NEW = '''        # Блоки вызовов берём из отрендеренного текста как есть: шаблон
        # сериализует аргументы по-своему (JSON для списков/словарей), и
        # ручная сборка строки не совпадала — вызовы выпадали из loss.
        while True:
            j = text.find("<tool_call>", cursor)
            if j < 0:
                break
            k = text.find("</tool_call>", j)
            if k < 0:
                break
            k += len("</tool_call>")
            spans.append((j, k))
            cursor = k
'''

src = open(P, encoding="utf-8").read()
if NEW in src:
    print("ALREADY_PATCHED")
    sys.exit(0)
if src.count(OLD) != 1:
    print("ANCHOR_COUNT", src.count(OLD))
    sys.exit(2)
stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-toolcalls-" + stamp
shutil.copy2(P, bak)
new = src.replace(OLD, NEW, 1)
open(P, "w", encoding="utf-8").write(new)
py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s"
      % (bak, hashlib.sha256(new.encode()).hexdigest()[:12]))
