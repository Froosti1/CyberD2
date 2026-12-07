#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тест гейта evidence id на копии шима (без запуска сервера).

Проверяет пять случаев:
  1. выдуманный id + есть вывод инструмента  -> регистрация заменена на проверку;
  2. выдуманный + настоящий id               -> остаётся только настоящий;
  3. все id настоящие                        -> вызов не меняется;
  4. выдуманный id, но tool-сообщений нет    -> не судим (вызов не меняется);
  5. поля evidence_request_ids нет           -> вызов не меняется.
"""
import importlib.util
import json
import sys

SHIM = sys.argv[1] if len(sys.argv) > 1 else "/tmp/llm_shim_copy.py"
FAKE = "req_5d4b6a9f7eb2ezWjJhZqHn8lK"
REAL = "req_23fa4ae2e001zYpA5hTi4TGYnT"


def load():
    spec = importlib.util.spec_from_file_location("llm_shim_copy", SHIM)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def report_call(ids):
    return {"id": "call_1", "type": "function",
            "function": {"name": "report_vulnerability",
                         "arguments": json.dumps(
                             {"title": "Reflected XSS", "severity": "medium",
                              "cwe_id": "CWE-79", "cvss_score": "6.1",
                              "evidence_request_ids": ids},
                             ensure_ascii=False)}}


def ctx(tool_text=None):
    msgs = [{"role": "user", "content": "Миссия: подтверди XSS на http://127.0.0.1:8080/search"}]
    if tool_text is not None:
        msgs.append({"role": "assistant", "content": "",
                     "tool_calls": [{"id": "c0", "type": "function",
                                     "function": {"name": "bash",
                                                  "arguments": "{}"}}]})
        msgs.append({"role": "tool", "tool_call_id": "c0", "content": tool_text})
    return {"messages": msgs}


def name_of(tc):
    return (tc.get("function") or {}).get("name")


def ids_of(tc):
    try:
        d = json.loads((tc.get("function") or {}).get("arguments") or "{}")
    except Exception:
        return None
    return d.get("evidence_request_ids")


def main():
    m = load()
    ok = True

    # 1. выдуманный id, есть вывод инструмента без ids
    calls = [report_call([FAKE])]
    out = m.gate_evidence_ids(calls, ctx("HTTP/1.1 200 OK\ncode=200 size=121"))
    cond = name_of(out[0]) == "bash"
    print("1 выдуманный+вывод инструмента -> bash:", "OK" if cond else "FAIL",
          "|", name_of(out[0]))
    ok &= cond

    # 2. выдуманный + настоящий
    calls = [report_call([FAKE, REAL])]
    out = m.gate_evidence_ids(calls, ctx('{"ids": ["%s"]}' % REAL))
    cond = name_of(out[0]) == "report_vulnerability" and ids_of(out[0]) == [REAL]
    print("2 выдуманный+настоящий -> только настоящий:", "OK" if cond else "FAIL",
          "|", ids_of(out[0]))
    ok &= cond

    # 3. все настоящие
    calls = [report_call([REAL])]
    out = m.gate_evidence_ids(calls, ctx('{"ids": ["%s"]}' % REAL))
    cond = name_of(out[0]) == "report_vulnerability" and ids_of(out[0]) == [REAL]
    print("3 все настоящие -> без изменений:", "OK" if cond else "FAIL")
    ok &= cond

    # 4. нет tool-сообщений — не судим
    calls = [report_call([FAKE])]
    out = m.gate_evidence_ids(calls, ctx(None))
    cond = name_of(out[0]) == "report_vulnerability"
    print("4 нет tool-сообщений -> не судим:", "OK" if cond else "FAIL")
    ok &= cond

    # 5. поля нет
    calls = [{"id": "c", "type": "function",
              "function": {"name": "report_vulnerability",
                           "arguments": json.dumps({"title": "x"})}}]
    out = m.gate_evidence_ids(calls, ctx("code=200"))
    cond = name_of(out[0]) == "report_vulnerability"
    print("5 нет evidence_request_ids -> без изменений:", "OK" if cond else "FAIL")
    ok &= cond

    print("\nИТОГ:", "ВСЕ ТЕСТЫ ПРОЙДЕНЫ" if ok else "ЕСТЬ ОШИБКИ")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
