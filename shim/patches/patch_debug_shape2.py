#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Заменяет _dbg_shape на версию с длинами и сниппетами всех ролей."""
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
OLD_START = "def _dbg_shape(data):"
NEW_FUNC = '''def _dbg_shape(data):
    """Временная диагностика формы запроса (удалить после разбора)."""
    try:
        tools = data.get("tools") or []
        if len(tools) < 50:
            return
        msgs = data.get("messages") or []
        rows = []
        for m in msgs[:10]:
            if not isinstance(m, dict):
                rows.append(["non-dict", str(type(m))])
                continue
            c = m.get("content")
            txt = _text_of(c)
            rows.append([m.get("role"), type(c).__name__, len(txt),
                         bool(m.get("tool_calls")), txt[:60]])
        with open("/var/log/shim-shape.log", "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%H:%M:%S ") + json.dumps(rows, ensure_ascii=False) + "\\n")
    except Exception:
        pass
'''


def main():
    src = open(SRC, encoding="utf-8").read()
    i = src.find(OLD_START)
    if i < 0:
        print("НЕТ _dbg_shape")
        return 1
    j = src.find("\n\n\ndef prime_fuse_from_transcript", i)
    if j < 0:
        print("НЕТ конца функции")
        return 1
    src = src[:i] + NEW_FUNC + src[j:]
    bak = SRC + ".bak-dbg2-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("диагностика обновлена, бэкап:", bak)
    return 0


if __name__ == "__main__":
    sys.exit(main())
