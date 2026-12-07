#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stub upstream for three shapes of a finished turn.

model=empty  -> content "", thinking "…" (the defect: answer hidden in reasoning)
model=normal -> content "…" (must pass through untouched)
model=tool   -> tool_call (must pass through untouched)
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

THINK = ("Разбираю вопрос. Нужно сравнить объект своего аккаунта и чужой.\n\n"
         "Правильный ответ: три шага — свой объект, чужой объект, сравнение.")


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n)
        try:
            mode = json.loads(body or b"{}").get("model", "empty")
        except Exception:
            mode = "empty"

        if mode == "normal":
            msg = {"role": "assistant", "content": "Пустой вывод не доказывает отсутствие уязвимости."}
            lines = [{"model": mode, "message": msg, "done": True, "done_reason": "stop"}]
        elif mode == "tool":
            msg = {"role": "assistant", "content": "",
                   "tool_calls": [{"function": {"name": "bash",
                                                "arguments": {"command": "id",
                                                              "description": "whoami"}}}]}
            lines = [{"model": mode, "message": msg, "done": True, "done_reason": "stop"}]
        else:
            lines = [
                {"model": mode, "message": {"role": "assistant", "content": "",
                                            "thinking": "Начинаю думать."}, "done": False},
                {"model": mode, "message": {"role": "assistant", "content": "",
                                            "thinking": THINK}, "done": True,
                 "done_reason": "stop"},
            ]

        data = b"".join(json.dumps(x, ensure_ascii=False).encode() + b"\n" for x in lines)
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 11450), H).serve_forever()
