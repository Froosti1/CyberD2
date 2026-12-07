#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка, что подмены шима печатают машинный маркер, а не русский echo.

Семь проверок:
  1. repeat guard            -> SHIM_GUARD=REPEAT, нет echo
  2. fuse повторной записи    -> SHIM_GUARD=REPORT_FUSE
  3. task/skill (не в списке) -> SHIM_GUARD=TOOL_NOT_ADVERTISED:task
  4. имя не из tmap           -> SHIM_GUARD=TOOL_NOT_ADVERTISED:browser_proof
  5. дубликат регистрации     -> SHIM_GUARD=REPORT_DUPLICATE
  6. перезапись tool-результата -> JSON-маркер, без русского абзаца
  7. санитизация имени        -> кавычки и `;` вырезаны, команда не инжектится
Плюс общий контроль: ни одна подстановка не содержит "echo" и кириллицы.
"""
import importlib.util
import json
import re
import sys
import time

SHIM = sys.argv[1] if len(sys.argv) > 1 else "/tmp/llm_shim_copy.py"
CYR = re.compile(r"[А-Яа-яЁё]")


def load():
    spec = importlib.util.spec_from_file_location("shim_guard_test", SHIM)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bash_call(cmd, desc="step"):
    return {"id": "c1", "type": "function",
            "function": {"name": "bash",
                         "arguments": json.dumps(
                             {"command": cmd, "description": desc},
                             ensure_ascii=False)}}


def report_call():
    return {"id": "c2", "type": "function",
            "function": {"name": "report_vulnerability",
                         "arguments": json.dumps(
                             {"title": "X", "severity": "medium"}, ensure_ascii=False)}}


def cmd_of(tc):
    try:
        return json.loads((tc.get("function") or {}).get("arguments") or "{}").get("command", "")
    except Exception:
        return ""


def name_of(tc):
    return (tc.get("function") or {}).get("name")


def main():
    m = load()
    injected = []
    ok = True

    def check(label, cond, extra=""):
        nonlocal ok
        print(("OK   " if cond else "FAIL ") + label + ("  | " + extra if extra else ""))
        ok &= bool(cond)

    # 1. repeat guard: третий вызов той же команды
    m._REPEAT_STATE.seen.clear()
    last = None
    for _ in range(m.REPEAT_LIMIT + 2):
        tc = bash_call("curl -s http://127.0.0.1:8080/search?q=x")
        m.fill_tool_defaults([tc], {"bash": {}, "report_vulnerability": {}})
        last = cmd_of(tc)
    injected.append(last)
    check("1 repeat guard -> маркер", "SHIM_GUARD=REPEAT" in last and "echo" not in last, last[:90])

    # 2. fuse
    m._fuse_set(True)
    tc = report_call()
    m.fill_tool_defaults([tc], {"bash": {}, "report_vulnerability": {}})
    c2 = cmd_of(tc)
    injected.append(c2)
    check("2 fuse -> REPORT_FUSE", "SHIM_GUARD=REPORT_FUSE" in c2 and name_of(tc) == "bash", c2[:90])
    m._fuse_set(False)

    # 3. инструмент вне списка рассылки
    tc = {"id": "c3", "type": "function",
          "function": {"name": "task", "arguments": json.dumps({"description": "x"})}}
    m.fill_tool_defaults([tc], {"bash": {}, "report_vulnerability": {}})
    c3 = cmd_of(tc)
    injected.append(c3)
    check("3 task -> TOOL_NOT_ADVERTISED:task",
          "SHIM_GUARD=TOOL_NOT_ADVERTISED" in c3 and "'task'" in c3, c3[:90])

    # 4. имя не из tmap
    tc = {"id": "c4", "type": "function",
          "function": {"name": "browser_proof", "arguments": json.dumps({"url": "x"})}}
    m.fill_tool_defaults([tc], {"bash": {}, "report_vulnerability": {}})
    c4 = cmd_of(tc)
    injected.append(c4)
    check("4 browser_proof -> TOOL_NOT_ADVERTISED",
          "SHIM_GUARD=TOOL_NOT_ADVERTISED" in c4 and "'browser_proof'" in c4,
          c4[:90])

    # 5. дубликат регистрации
    m._LAST_REG[0] = time.time()
    tc = report_call()
    m.guard_duplicate_report([tc], {"messages": []}, {"bash": {}, "report_vulnerability": {}})
    c5 = cmd_of(tc)
    injected.append(c5)
    check("5 duplicate -> REPORT_DUPLICATE", "SHIM_GUARD=REPORT_DUPLICATE" in c5, c5[:90])

    # 6. перезапись tool-результата
    data = {"messages": [{"role": "tool", "content": "duplicate registration blocked"}]}
    m.rewrite_duplicate_results(data)
    content = data["messages"][0]["content"]
    try:
        meta = json.loads(content)
    except Exception:
        meta = {}
    check("6 tool-результат -> JSON-маркер",
          meta.get("shim") == "duplicate_report" and not CYR.search(content), str(content)[:90])

    # 7. санитизация имени с инъекцией
    evil = "x'; rm -rf / #"
    tc = {"id": "c7", "type": "function",
          "function": {"name": evil, "arguments": json.dumps({})}}
    m.fill_tool_defaults([tc], {"bash": {}, "report_vulnerability": {}})
    c7 = cmd_of(tc)
    injected.append(c7)
    check("7 санитизация имени",
          "rm -rf" not in c7 and ";" not in c7.split(">&2")[0].replace("#", ""),
          c7[:110])

    # общий контроль
    bad = [c for c in injected if "echo" in c or CYR.search(c)]
    check("8 ни одна подстановка не содержит echo/кириллицы", not bad,
          ("; ".join(c[:50] for c in bad)) if bad else "")

    print("\nИТОГ:", "ВСЕ ТЕСТЫ ПРОЙДЕНЫ" if ok else "ЕСТЬ ОШИБКИ")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
