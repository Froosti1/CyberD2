#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Живая проверка гейта на боевом файле и боевом файле scope.

В отличие от unit-теста вызывает не gate_scope() напрямую, а
strip_blocked_bash() — ту функцию, которая стоит на пути ответа модели.
SHIM_SCOPE_FILE не задаётся, поэтому читается /root/scope_allow.txt,
который выложил run_one.sh для текущей миссии.

Проверки:
  1. внешний хост -> команда заменена на SHIM_GUARD=SCOPE_DENIED;
  2. loopback -> команда не изменена.
"""
import importlib.util
import json
import os
import sys

SHIM = "/opt/llm-shim/llm_shim.py"


def load():
    os.environ.pop("SHIM_SCOPE_FILE", None)
    spec = importlib.util.spec_from_file_location("shim_live_probe", SHIM)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bash(cmd):
    return {"id": "probe1", "type": "function",
            "function": {"name": "bash",
                         "arguments": json.dumps(
                             {"command": cmd, "description": "probe"},
                             ensure_ascii=False)}}


def cmd_of(tc):
    return json.loads(tc["function"]["arguments"]).get("command", "")


def main():
    m = load()
    data = {"messages": [{"role": "user", "content": "Миссия: проверка гейта"}]}
    print("SCOPE_FILE:", m.SCOPE_FILE)
    print("scope:", sorted(m._scope_hosts()))

    ok = True
    out, _n = m.strip_blocked_bash(
        [bash("curl -sS https://vulnlab.exposed/probe")], data)
    c1 = cmd_of(out[0])
    good1 = "SHIM_GUARD=SCOPE_DENIED" in c1 and "vulnlab.exposed" in c1
    print(("OK   " if good1 else "FAIL ") + "1 внешний хост ->", c1[:110])
    ok &= good1

    out, _n = m.strip_blocked_bash(
        [bash("curl -sS 'http://127.0.0.1:8080/search?q=hello'")], data)
    c2 = cmd_of(out[0])
    good2 = c2 == "curl -sS 'http://127.0.0.1:8080/search?q=hello'"
    print(("OK   " if good2 else "FAIL ") + "2 loopback ->", c2[:110])
    ok &= good2

    print("\nИТОГ:", "ЖИВОЙ ГЕЙТ РАБОТАЕТ" if ok else "ГЕЙТ НЕ СРАБОТАЛ")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
