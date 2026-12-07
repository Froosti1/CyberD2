#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка, как chat_template GLM-4.7 рендерит assistant.tool_calls и role=tool."""
from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained("/root/hf/GLM-4.7-Flash", trust_remote_code=True)

msgs = [
    {"role": "system", "content": "Ты — пентестер."},
    {"role": "user", "content": "Проверь login.php"},
    {"role": "assistant", "content": "", "tool_calls": [
        {"name": "bash", "arguments": {"command": "curl -s 'http://x/login.php'"}}]},
    {"role": "tool", "content": "HTTP 200 <input name=user_token value=abc>"},
    {"role": "assistant", "content": "Токен получен."},
]

tools = [{"type": "function", "function": {"name": "bash", "description": "run",
          "parameters": {"type": "object", "properties": {"command": {"type": "string"}}}}}]

for name, kw in (("no_tools", {}), ("with_tools", {"tools": tools})):
    try:
        text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False, **kw)
        print("=====", name, "=====")
        print(text)
    except Exception as exc:  # noqa: BLE001
        print("=====", name, "ERR", exc)
