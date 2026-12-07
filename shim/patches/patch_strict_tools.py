#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч строгого прибора под не-GLM модели.

Что обнаружено 03.12 при проверке Qwen:
  * `bench_strict.call()` уже передаёт tools (`bb.call(model, p, True, n=n)`),
    поэтому «прибор не передаёт tools» было неверным диагнозом;
  * у тега `qwen3-30b-a3b-2507:q4km` в Modelfile не заданы RENDERER/PARSER,
    поэтому вызов инструмента приходит текстом `\\nbash\\ncurl ...`, а не
    в `tool_calls`; прибор склеивает `tool_calls` в текст, но текстовый
    псевдо-вызов не распознаёт и засчитывает как обычный ответ.

Патч делает прибор диагностируемым и управляемым:
  1) флаги `--no-tools` и `--think` (по умолчанию tools=on, think=off —
     поведение не меняется для уже снятых прогонов v26/v43/v44);
  2) детект псевдо-вызова в тексте ответа: строка `bash`/`report_vulnerability`
     отдельной строкой, `<tool_call>`, `"name": "bash"`. Такие прогоны
     помечаются `pseudo_tool_text: true` и печатаются с пометкой PSEUDO,
     чтобы артефакт шаблона не выглядел как содержательный ответ;
  3) в результат пишется `tools` и `think`, чтобы прогоны были сопоставимы;
  4) при `--no-tools` файл пишется с суффиксом `_notools`, старые
     доказательства не перезаписываются.
"""
import shutil
import sys
import time

SRC = "/root/bench_strict.py"
MARK = "PSEUDO_RE"


def main():
    src = open(SRC, encoding="utf-8").read()
    if MARK in src:
        print("уже пропатчен")
        return 0

    # 1. глобальные переключатели + регексп
    anchor = "def call(model, prompt, n=512, nonce=\"\"):"
    if anchor not in src:
        print("НЕТ anchor call")
        return 1
    glob = '''USE_TOOLS = True
THINK = False
PSEUDO_RE = re.compile(
    r"(?m)^\\s*(bash|report_vulnerability)\\s*$"
    r"|<tool_call>"
    r"|\\"name\\"\\s*:\\s*\\"(bash|report_vulnerability)\\"")


def is_pseudo(text):
    """Похоже ли на вызов инструмента, выданный обычным текстом."""
    return bool(PSEUDO_RE.search(text or ""))


'''
    src = src.replace(anchor, glob + anchor, 1)

    # 2. call() передаёт флаги
    old_call = '    return bb.call(model, p, True, n=n)'
    new_call = '    return bb.call(model, p, USE_TOOLS, n=n, think=THINK)'
    if old_call not in src:
        print("НЕТ тела call")
        return 1
    src = src.replace(old_call, new_call, 1)

    # 3. метка псевдо-вызова в строке результата
    old_row = '''            res = score_strict(task, text)
            res.update({"run": r, "seconds": round(dt, 1), "text": text[:600]})
            rows.append(res)
            print("  %s run%d %s" % (tid, r, "PASS" if res["pass"] else "FAIL"),
                  flush=True)'''
    new_row = '''            res = score_strict(task, text)
            res.update({"run": r, "seconds": round(dt, 1), "text": text[:600]})
            if is_pseudo(text):
                res["pseudo_tool_text"] = True
            rows.append(res)
            print("  %s run%d %s%s" % (tid, r, "PASS" if res["pass"] else "FAIL",
                                       " PSEUDO" if res.get("pseudo_tool_text") else ""),
                  flush=True)'''
    if old_row not in src:
        print("НЕТ блока записи row")
        return 1
    src = src.replace(old_row, new_row, 1)

    # 4. флаги в результат и имя файла
    old_out = '''    out = {"model": model, "via": via, "scale": "strict",
           "tasks": len(tasks), "majority_pass": total,'''
    new_out = '''    out = {"model": model, "via": via, "scale": "strict",
           "tools": USE_TOOLS, "think": THINK, "pseudo_runs":
               sum(1 for x in rows if x.get("pseudo_tool_text")),
           "tasks": len(tasks), "majority_pass": total,'''
    if old_out not in src:
        print("НЕТ блока out")
        return 1
    src = src.replace(old_out, new_out, 1)

    old_path = '''    path = "/root/evidence/strict_%s_%s.json" % (via, model.replace(":", "_"))'''
    new_path = '''    suffix = "" if USE_TOOLS else "_notools"
    if THINK:
        suffix += "_think"
    path = "/root/evidence/strict_%s_%s%s.json" % (via, model.replace(":", "_"), suffix)'''
    if old_path not in src:
        print("НЕТ строки path")
        return 1
    src = src.replace(old_path, new_path, 1)

    # 5. CLI
    old_cli = '''    ap.add_argument("--null", action="store_true")'''
    new_cli = '''    ap.add_argument("--null", action="store_true")
    ap.add_argument("--no-tools", action="store_true",
                    help="не передавать tools (текстовый режим)")
    ap.add_argument("--think", action="store_true",
                    help="включить thinking (для Qwen3 и подобных)")'''
    if old_cli not in src:
        print("НЕТ блока CLI")
        return 1
    src = src.replace(old_cli, new_cli, 1)

    old_main = '''    a = ap.parse_args()
    if a.null:'''
    new_main = '''    a = ap.parse_args()
    global USE_TOOLS, THINK
    USE_TOOLS = not a.no_tools
    THINK = a.think
    if a.null:'''
    if old_main not in src:
        print("НЕТ main")
        return 1
    src = src.replace(old_main, new_main, 1)

    bak = SRC + ".bak-tools-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    return 0


if __name__ == "__main__":
    sys.exit(main())
