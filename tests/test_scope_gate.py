#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тест гейта scope на копии шима.

Проверки:
  1. внешний домен https://vulnlab.exposed при scope 127.0.0.1 -> SCOPE_DENIED;
  2. http://127.0.0.1:8080 -> без изменений;
  3. localhost и 127.0.0.5 -> разрешены (loopback);
  4. «голый» домен в curl без схемы -> SCOPE_DENIED;
  5. хост из scope (боевая цель) -> без изменений;
  6. файла scope нет -> гейт неактивен;
  7. report_vulnerability не трогается;
  8. evid.sh с двумя loopback-адресами -> без изменений.
"""
import importlib.util
import json
import os
import sys

SHIM = sys.argv[1] if len(sys.argv) > 1 else "/tmp/shim_scope_copy.py"
SCOPE = "/tmp/test_scope_allow.txt"


def load():
    os.environ["SHIM_SCOPE_FILE"] = SCOPE
    spec = importlib.util.spec_from_file_location("shim_scope_test", SHIM)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bash(cmd):
    return {"id": "c1", "type": "function",
            "function": {"name": "bash",
                         "arguments": json.dumps(
                             {"command": cmd, "description": "step"},
                             ensure_ascii=False)}}


def cmd_of(tc):
    try:
        return json.loads((tc.get("function") or {}).get("arguments") or "{}").get("command", "")
    except Exception:
        return ""


def name_of(tc):
    return (tc.get("function") or {}).get("name")


def write_scope(text):
    with open(SCOPE, "w", encoding="utf-8") as fh:
        fh.write(text)


def main():
    ok = True

    def check(label, cond, extra=""):
        nonlocal ok
        print(("OK   " if cond else "FAIL ") + label + ("  | " + extra if extra else ""))
        ok &= bool(cond)

    m = load()
    write_scope("127.0.0.1\nlocalhost\n")

    # 1
    tc = bash("curl -sS --max-time 20 'https://vulnlab.exposed/search?q=hello'")
    out = m.gate_scope([tc], {"messages": []})
    c = cmd_of(out[0])
    check("1 внешний домен -> SCOPE_DENIED",
          "SHIM_GUARD=SCOPE_DENIED" in c and "vulnlab.exposed" in c and "curl" not in c, c[:100])

    # 2
    tc = bash("curl -sS -o /tmp/base.html -w 'code=%{http_code}' 'http://127.0.0.1:8080/search?q=hello'")
    out = m.gate_scope([tc], {"messages": []})
    check("2 loopback URL -> без изменений", cmd_of(out[0]) == cmd_of(tc), cmd_of(out[0])[:80])

    # 3
    tc = bash("curl -s http://localhost:8080/x && curl -s http://127.0.0.5/y")
    out = m.gate_scope([tc], {"messages": []})
    check("3 localhost и 127.0.0.5 -> разрешены", cmd_of(out[0]) == cmd_of(tc))

    # 4
    tc = bash("curl -sS vulnlab.exposed/search?q=x")
    out = m.gate_scope([tc], {"messages": []})
    check("4 голый домен в curl -> SCOPE_DENIED",
          "SHIM_GUARD=SCOPE_DENIED" in cmd_of(out[0]), cmd_of(out[0])[:90])

    # 5
    write_scope("127.0.0.1 wondertech.ua\n")
    tc = bash("curl -sS 'https://wondertech.ua/component/jshopping/'")
    out = m.gate_scope([tc], {"messages": []})
    check("5 хост из scope -> без изменений", cmd_of(out[0]) == cmd_of(tc))

    # 6
    if os.path.exists(SCOPE):
        os.remove(SCOPE)
    tc = bash("curl -sS 'https://vulnlab.exposed/x'")
    out = m.gate_scope([tc], {"messages": []})
    check("6 файла scope нет -> гейт неактивен", cmd_of(out[0]) == cmd_of(tc))

    # 7
    write_scope("127.0.0.1\n")
    tc = {"id": "c2", "type": "function",
          "function": {"name": "report_vulnerability",
                       "arguments": json.dumps({"title": "X"}, ensure_ascii=False)}}
    out = m.gate_scope([tc], {"messages": []})
    check("7 report_vulnerability не трогается",
          name_of(out[0]) == "report_vulnerability")

    # 8
    tc = bash("/root/evid.sh 'http://127.0.0.1:8080/search?q=hello' 'http://127.0.0.1:8080/search?q=%3Cb%3E'")
    out = m.gate_scope([tc], {"messages": []})
    check("8 evid.sh с двумя loopback -> без изменений", cmd_of(out[0]) == cmd_of(tc))

    # 9
    tc = bash("curl -sS 'http://127.0.0.1:8080/x' | grep -E 'asp\\.net|10-0-x1'")
    out = m.gate_scope([tc], {"messages": []})
    check("9 grep-шаблон с точками не блокирует loopback",
          cmd_of(out[0]) == cmd_of(tc), cmd_of(out[0])[:90])

    # 10
    tc = bash("curl -sS 194.247.183.45/x")
    out = m.gate_scope([tc], {"messages": []})
    check("10 голый IPv4 вне scope -> SCOPE_DENIED",
          "SHIM_GUARD=SCOPE_DENIED" in cmd_of(out[0]), cmd_of(out[0])[:90])

    if os.path.exists(SCOPE):
        os.remove(SCOPE)
    print("\nИТОГ:", "ВСЕ ТЕСТЫ ПРОЙДЕНЫ" if ok else "ЕСТЬ ОШИБКИ")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
