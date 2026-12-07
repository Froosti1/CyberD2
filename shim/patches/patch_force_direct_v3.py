#!/usr/bin/env python3
"""force_report_direct: не терять инъекцию из-за логирования.

t39/t40: POLICY force_direct писался, но вызов не исполнялся. В SSE-ветке
после подстановки синтетического вызова стоит
    note_fence(json.loads(_tc["function"]["arguments"])["command"])
У bash-вызова ключ "command" есть, у report_vulnerability — нет: KeyError,
который ловит общий except Exception: pass. В результате чанк с tool_calls
не отправлялся вовсе, и отчёт молча терялся. Здесь логирование делается
безопасным, а сама инъекция — нет.
"""
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

old = """                                    note_fence(json.loads(_tc["function"]["arguments"])["command"])"""
new = """                                    try:
                                        _a = json.loads(_tc["function"]["arguments"])
                                        note_fence(_a.get("command") or
                                                   ("tool:" + _tc["function"]["name"]))
                                    except Exception:
                                        pass"""
if old in src:
    src = src.replace(old, new, 1)
elif "_a.get(\"command\") or" in src:
    print("уже пропатчено")
else:
    print("НЕ НАЙДЕНА строка note_fence", file=sys.stderr)
    sys.exit(2)

if src == orig:
    sys.exit(0)

stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-fd3-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-fd3-" + stamp)
