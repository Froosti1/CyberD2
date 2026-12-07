#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч train_qlora.py: маскирование учит и текстовые ответы, и <tool_call>bash..."""
import shutil
import sys
import time

SRC = "/root/train_qlora.py"
BAK = "/root/train_qlora.py.bak-tc-%s" % time.strftime("%Y%m%d-%H%M%S")

OLD = '''    spans = []
    cursor = 0
    for m in messages:
        if m["role"] != "assistant":
            continue
        content = m["content"]
        i = text.find(content, cursor)
        if i < 0:
            # шаблон мог изменить пробелы — ищем по первым 60 символам
            probe = content[:60]
            i = text.find(probe, cursor) if probe else -1
        if i < 0:
            continue
        spans.append((i, i + len(content)))
        cursor = i + len(content)
'''

NEW = '''    spans = []
    cursor = 0
    for m in messages:
        if m["role"] != "assistant":
            continue
        content = m.get("content") or ""
        if content:
            i = text.find(content, cursor)
            if i < 0:
                # шаблон мог изменить пробелы — ищем по первым 60 символам
                probe = content[:60]
                i = text.find(probe, cursor) if probe else -1
            if i >= 0:
                spans.append((i, i + len(content)))
                cursor = i + len(content)
        # tool_calls рендерятся шаблоном как <tool_call>name<arg_key>..</arg_key>
        # <arg_value>..</arg_value></tool_call>; строковые значения идут без
        # кавычек, поэтому блок восстанавливается точно и попадает в loss.
        for tc in (m.get("tool_calls") or []):
            block = "<tool_call>" + tc.get("name", "")
            for k, v in (tc.get("arguments") or {}).items():
                block += "<arg_key>%s</arg_key><arg_value>%s</arg_value>" % (k, v)
            block += "</tool_call>"
            j = text.find(block, cursor)
            if j >= 0:
                spans.append((j, j + len(block)))
                cursor = j + len(block)
'''

src = open(SRC, encoding="utf-8").read()
if 'tool_calls' in src and OLD not in src:
    print("ALREADY_PATCHED")
    sys.exit(0)
if OLD not in src:
    print("OLD_BLOCK_NOT_FOUND")
    sys.exit(1)

shutil.copy2(SRC, BAK)
src = src.replace(OLD, NEW, 1)
open(SRC, "w", encoding="utf-8").write(src)
print("PATCHED backup=%s" % BAK)
