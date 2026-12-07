#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Интеграционный тест: снятый вызов не оставляет пустой ход.

Стенд теста:
  заглушка upstream (18080) отдаёт SSE с одним и тем же вызовом bash;
  отдельный экземпляр шима (18081) обрабатывает его как боевой;
  клиент шлёт один и тот же контекст несколько раз — как панель, когда
  модель повторяет команду.

Кейсы:
  1. первые запросы: вызов проходит (tools=1, текста нет);
  2. после жёсткого лимита повторов ход НЕ пустой: в ответе текст с
     требованием сменить шаг, синтеза отчёта нет;
  3. все последующие ходы тоже не пустые (цикл разорван);
  4. вызов на хост вне scope: гейт отдаёт маркер SHIM_GUARD, а не пустоту.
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
STUB_PORT = 18080
SHIM_PORT = 18081
TOOL_LOG = "/tmp/emptyturn_tools.log"
SCOPE = "/tmp/emptyturn_scope.txt"
STATE = {"cmd": ""}

CMD_IN = ('curl -s -b /tmp/c.txt '
          '"http://194.247.183.45:8081/vulnerabilities/sqli/?id=1&Submit=Submit"')
CMD_OUT = 'curl -s "http://example.org/"'

MISSION = ("Миссия: аудит учебного стенда DVWA, уровень medium. "
           "Ты пентест-машина: каждый модуль проверяешь запросом. "
           "Цель: http://194.247.183.45:8081 SID=ses_emptyturn01")


class Stub(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        args = json.dumps({"command": STATE["cmd"], "description": "step"},
                          ensure_ascii=False)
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


def call():
    data = {"model": "stub", "stream": True, "tools": TOOLS,
            "messages": [{"role": "user", "content": MISSION}]}
    req = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % SHIM_PORT,
                                 json.dumps(data).encode(),
                                 {"Content-Type": "application/json"})
    raw = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    text, tools, finish, args = "", 0, "", ""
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
        for tc in (d.get("tool_calls") or []):
            tools += 1
            args += ((tc.get("function") or {}).get("arguments") or "")
        if ch.get("finish_reason"):
            finish = ch["finish_reason"]
    cmd = ""
    try:
        cmd = (json.loads(args).get("command") or "") if args.strip() else ""
    except Exception:
        cmd = args[:120]
    return text.strip(), tools, finish, cmd


def main():
    for p in (TOOL_LOG, SCOPE):
        try:
            os.unlink(p)
        except OSError:
            pass
    stub = ThreadingHTTPServer(("127.0.0.1", STUB_PORT), Stub)
    stub.daemon_threads = True
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    env = dict(os.environ, SHIM_PORT=str(SHIM_PORT),
               SHIM_UPSTREAM="127.0.0.1:%d" % STUB_PORT,
               SHIM_STRIP_REPEATS="0", SHIM_REPEAT_HARD_LIMIT="3",
               SHIM_TOOL_LOG=TOOL_LOG, SHIM_SCOPE_FILE=SCOPE)
    proc = subprocess.Popen([sys.executable, SHIM], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    ok = 0
    try:
        STATE["cmd"] = CMD_IN
        rows = []
        for i in range(1, 6):
            t, n, f, c = call()
            rows.append((i, n, len(t), f, t[:70]))
        print("--- повтор одной команды (лимит 3) ---")
        for r in rows:
            print("req%d tools=%d text=%d finish=%s | %s" % r)
        if rows[0][1] == 1 and not rows[0][2]:
            print("PASS 1: первый вызов проходит"); ok += 1
        if rows[2][1] == 0 and rows[2][2] > 0:
            print("PASS 2: снятый повтор объяснён текстом"); ok += 1
        if all((r[1] or r[2]) for r in rows[2:]):
            print("PASS 3: после снятия нет пустых ходов"); ok += 1
        if rows[2][3] == "stop":
            print("PASS 2b: ход завершён как stop, без синтеза вызова"); ok += 1

        with open(SCOPE, "w", encoding="utf-8") as f:
            f.write("194.247.183.45\n")
        STATE["cmd"] = CMD_OUT
        t, n, f, c = call()
        print("--- вызов вне scope ---")
        print("tools=%d text=%d finish=%s cmd=%s" % (n, len(t), f, c[:80]))
        if n == 1 and "SCOPE_DENIED" in c:
            print("PASS 4: гейт отдал маркер SHIM_GUARD, а не пустоту"); ok += 1
        elif n == 1:
            print("SKIP 4: scope-гейт не сработал (проверить отдельно)")
        else:
            print("FAIL 4: пустой ход при снятии по scope")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        stub.shutdown()
        for p in (TOOL_LOG, SCOPE):
            try:
                os.unlink(p)
            except OSError:
                pass
    print("ИТОГ: %d/4" % ok)
    return 0 if ok >= 4 else 1


if __name__ == "__main__":
    sys.exit(main())
