#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_v49_behavior.py — проверяет, вызывает ли v49 report_vulnerability.

Берёт валидационные траектории (те, что модель НЕ видела при обучении),
отрезает финальный вызов отчёта и просит модель продолжить. Считается доля
ответов, где модель вызвала report_vulnerability с реальным req_ id из
вывода инструмента.

Это прямая проверка навыка «увидел улику → зарегистрировал находку»,
которого не было ни в v47, ни в v48 (у них вызовы отчёта выпадали из loss).
"""
import json
import re
import sys
import urllib.request

MODEL = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-ft:v49"
DS = "/root/datasets/exploits_traj3/val.jsonl"
URL = "http://127.0.0.1:11434/api/chat"
ID_RE = re.compile(r"req_[0-9a-f]{6,}")

TOOLS = [
    {"type": "function", "function": {
        "name": "bash",
        "description": "Выполнить shell-команду на стенде",
        "parameters": {"type": "object", "properties": {
            "command": {"type": "string"}, "description": {"type": "string"}},
            "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "report_vulnerability",
        "description": "Зарегистрировать подтверждённую находку",
        "parameters": {"type": "object", "properties": {
            "title": {"type": "string"},
            "description": {"type": "string"},
            "endpoint": {"type": "string"},
            "severity": {"type": "string"},
            "cwe_id": {"type": "string"},
            "cvss_score": {"type": "number"},
            "poc": {"type": "string"},
            "steps_to_reproduce": {"type": "string"},
            "recommendation": {"type": "string"},
            "evidence_request_ids": {"type": "array",
                                     "items": {"type": "string"}}},
            "required": ["title", "endpoint", "severity",
                         "evidence_request_ids"]}}},
]


def ask(msgs):
    body = json.dumps({"model": MODEL, "messages": msgs, "tools": TOOLS,
                       "stream": False,
                       "options": {"num_predict": 900, "temperature": 0.1}}).encode()
    req = urllib.request.Request(URL, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode())


def main():
    total = reported = id_ok = 0
    rows = []
    for line in open(DS, encoding="utf-8"):
        rec = json.loads(line)
        msgs = rec["messages"]
        # Обрезаем всё после последнего вывода инструмента перед отчётом.
        cut = len(msgs)
        for i, m in enumerate(msgs):
            if m.get("tool_calls") and m["tool_calls"][0].get("name") == "report_vulnerability":
                cut = i
                break
        if cut == len(msgs):
            continue
        head = [{"role": m["role"], "content": m.get("content") or ""}
                if not m.get("tool_calls") else
                {"role": m["role"], "content": m.get("content") or "",
                 "tool_calls": m["tool_calls"]}
                for m in msgs[:cut]]
        evid_text = "\n".join(str(m.get("content") or "") for m in msgs[:cut]
                              if m.get("role") == "tool")
        ids = set(ID_RE.findall(evid_text))
        total += 1
        try:
            out = ask(head)
        except Exception as exc:  # noqa: BLE001
            rows.append(("ERR", str(exc)[:80], "", ""))
            continue
        msg = out.get("message") or {}
        calls = msg.get("tool_calls") or []
        rep = [c for c in calls
               if (c.get("function") or {}).get("name") == "report_vulnerability"]
        got_ids, ok = [], False
        if rep:
            reported += 1
            args = rep[0]["function"].get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            got_ids = args.get("evidence_request_ids") or []
            ok = any(i in ids for i in got_ids if isinstance(i, str))
            id_ok += 1 if ok else 0
        mod = (rec.get("meta") or {}).get("module", "")
        rows.append((mod, "REPORT" if rep else "no_report",
                     ",".join(got_ids)[:24], ""))
    print(json.dumps({"model": MODEL, "cases": total, "reported": reported,
                      "id_from_output": id_ok}, ensure_ascii=False))
    for r in rows:
        print("%-11s %-10s %s" % r[:3])
    return 0


if __name__ == "__main__":
    sys.exit(main())
