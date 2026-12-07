#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тест: счётчики повторов принадлежат миссии, а не промпту.

Стенд: заглушка upstream отдаёт один и тот же вызов bash; отдельный
экземпляр шима считает повторы с лимитом 3. Файл сессии раннера
(/tmp/cs_evid_session) переключается между «миссиями», постановка при
этом одинаковая — как у всех прогонов DVWA medium.

Кейсы:
  1. миссия A: третий одинаковый вызов снимается (текст вместо вызова);
  2. миссия B, тот же промпт: первый вызов проходит (счётчик не унаследован);
  3. возврат в A: команда всё ещё заблокирована;
  4. B снова: вызов проходит.
"""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SHIM = "/opt/llm-shim/llm_shim.py"
STUB_PORT = 18082
SHIM_PORT = 18083
SID_FILE = "/tmp/cs_evid_session"
FLAG_FILE = "/tmp/cs_evid_mission"
CMD = 'curl -s -b /tmp/c.txt "http://194.247.183.45:8081/vulnerabilities/sqli/?id=1"'
MISSION = ("Миссия: аудит учебного стенда DVWA, уровень medium. "
           "Цель: http://194.247.183.45:8081")


class Stub(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        args = json.dumps({"command": CMD, "description": "step"}, ensure_ascii=False)
        chunks = [
            {"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""},
                          "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "id": "call_t1", "type": "function",
                 "function": {"name": "bash", "arguments": ""}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {"arguments": args}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
        ]
        body = b"".join(b"data: " + json.dumps(c, ensure_ascii=False).encode() + b"\n\n"
                        for c in chunks) + b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


TOOLS = [{"type": "function", "function": {
    "name": "bash", "description": "run shell",
    "parameters": {"type": "object",
                   "properties": {"command": {"type": "string"},
                                  "description": {"type": "string"}},
                   "required": ["command"]}}}]


def use_sid(sid):
    with open(SID_FILE, "w", encoding="utf-8") as f:
        f.write(sid + "\n")
    open(FLAG_FILE, "w", encoding="utf-8").write("1\n")


def call():
    data = {"model": "stub", "stream": True, "tools": TOOLS,
            "messages": [{"role": "user", "content": MISSION}]}
    req = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % SHIM_PORT,
                                 json.dumps(data).encode(),
                                 {"Content-Type": "application/json"})
    raw = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    text, tools = "", 0
    for line in raw.splitlines():
        if not line.startswith("data: "):
            continue
        p = line[6:].strip()
        if p == "[DONE]":
            continue
        try:
            o = json.loads(p)
        except Exception:
            continue
        ch = (o.get("choices") or [{}])[0]
        d = ch.get("delta") or {}
        if isinstance(d.get("content"), str):
            text += d["content"]
        if d.get("tool_calls"):
            tools += 1
    return text.strip(), tools


def main():
    use_sid("ses_keytestAAAAAA")
    stub = ThreadingHTTPServer(("127.0.0.1", STUB_PORT), Stub)
    stub.daemon_threads = True
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    env = dict(os.environ, SHIM_PORT=str(SHIM_PORT),
               SHIM_UPSTREAM="127.0.0.1:%d" % STUB_PORT,
               SHIM_STRIP_REPEATS="0", SHIM_REPEAT_HARD_LIMIT="3",
               SHIM_TOOL_LOG="/tmp/keytest_tools.log")
    proc = subprocess.Popen([sys.executable, SHIM], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    ok = 0
    try:
        res = [call() for _ in range(3)]
        print("A:", ["tools=%d text=%d" % (n, len(t)) for t, n in res])
        if res[0][1] == 1 and res[1][1] == 1 and res[2][1] == 0 and res[2][0]:
            print("PASS 1: в миссии A третий вызов снят и объяснён"); ok += 1

        use_sid("ses_keytestBBBBBB")
        t, n = call()
        print("B1: tools=%d text=%d" % (n, len(t)))
        if n == 1:
            print("PASS 2: новая миссия начала счёт с нуля"); ok += 1

        use_sid("ses_keytestAAAAAA")
        t, n = call()
        print("A4: tools=%d text=%d" % (n, len(t)))
        if n == 0:
            print("PASS 3: в миссии A команда по-прежнему заблокирована"); ok += 1

        use_sid("ses_keytestBBBBBB")
        t, n = call()
        print("B2: tools=%d text=%d" % (n, len(t)))
        if n == 1:
            print("PASS 4: счётчик миссии B не тронут чужой миссией"); ok += 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        stub.shutdown()
        for p in (SID_FILE, FLAG_FILE, "/tmp/keytest_tools.log"):
            try:
                os.unlink(p)
            except OSError:
                pass
    print("ИТОГ: %d/4" % ok)
    return 0 if ok == 4 else 1


if __name__ == "__main__":
    sys.exit(main())
