#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Временная диагностика: пишет форму messages для запросов с tools>=50."""
import hashlib
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
OLD = '''                    prime_fuse_from_transcript(data)'''
NEW = '''                    _dbg_shape(data)
                    prime_fuse_from_transcript(data)'''

FUNC = '''

def _dbg_shape(data):
    """Временная диагностика формы запроса (удалить после разбора)."""
    try:
        tools = data.get("tools") or []
        if len(tools) < 50:
            return
        msgs = data.get("messages") or []
        rows = []
        for m in msgs[:8]:
            if not isinstance(m, dict):
                rows.append(["non-dict", str(type(m))])
                continue
            c = m.get("content")
            rows.append([m.get("role"), type(c).__name__,
                         _text_of(c)[:70] if m.get("role") == "user" else ""])
        with open("/var/log/shim-shape.log", "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%H:%M:%S ") + json.dumps(rows, ensure_ascii=False) + "\\n")
    except Exception:
        pass

'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if "_dbg_shape" in src:
        print("уже есть")
        return 0
    anchor = "def prime_fuse_from_transcript(data):"
    if anchor not in src:
        print("НЕТ anchor")
        return 1
    src = src.replace(anchor, FUNC.strip("\n") + "\n\n\n" + anchor, 1)
    if OLD not in src:
        print("НЕТ места вызова")
        return 1
    src = src.replace(OLD, NEW, 1)
    bak = SRC + ".bak-dbg-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("диагностика включена, бэкап:", bak)
    return 0


if __name__ == "__main__":
    sys.exit(main())
