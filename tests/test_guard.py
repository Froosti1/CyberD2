#!/usr/bin/env python3
"""Deterministic check of strip_tools_after_success in the shim.

A: report success is the tail of the transcript -> tools must be removed.
B: control, no report -> tools stay, model may call one.
C: a new user mission follows the report -> tools must stay available.
"""
import json
import time
import urllib.request

URL = "http://127.0.0.1:11435/v1/chat/completions"
MODEL = "glm-4.7-flash-ft:v13"
TOOLS = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "run a shell command",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string"},
                                      "description": {"type": "string"}},
                       "required": ["command", "description"]},
    },
}]

REPORT_TC = {"role": "assistant", "content": "",
             "tool_calls": [{"id": "call_1", "type": "function",
                             "function": {"name": "report_vulnerability",
                                          "arguments": "{\"title\":\"XSS\"}"}}]}
REPORT_RESULT = {"role": "tool", "tool_call_id": "call_1",
                 "content": "{\"ok\":true,\"vulnerability_id\":\"VULN-9f2c\",\"status\":\"recorded\"}"}


def call(messages):
    body = json.dumps({"model": MODEL, "messages": messages, "tools": TOOLS,
                       "stream": False, "options": {"num_predict": 60}}).encode()
    req = urllib.request.Request(URL, data=body,
                                headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.loads(r.read())
    return data, round(time.time() - t0, 1)


def summarize(name, data):
    msg = (data.get("choices") or [{}])[0].get("message") or {}
    calls = msg.get("tool_calls") or []
    names = [((c.get("function") or {}).get("name")) for c in calls]
    text = (msg.get("content") or "").strip().replace("\n", " ")[:90]
    print("%s: tool_calls=%d names=%s text=%r" % (name, len(calls), names, text))


base = [{"role": "system", "content": "Ты пентест-агент. Отвечай коротко."},
        {"role": "user", "content": "Проверь отражение параметра q и зарегистрируй находку."}]

data, dt = call(base + [{"role": "user", "content": "Продолжай: выполни проверку через bash."}])
summarize("B_control(%.1fs)" % dt, data)

data, dt = call(base + [REPORT_TC, REPORT_RESULT])
summarize("A_after_success(%.1fs)" % dt, data)

new_mission = REPORT_RESULT.copy()
data, dt = call(base + [REPORT_TC, new_mission,
                        {"role": "user", "content": "Новая миссия: проверь заголовки https://example.org через bash."}])
summarize("C_new_mission(%.1fs)" % dt, data)
