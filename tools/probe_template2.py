#!/usr/bin/env python3
"""Probe which message/tool shapes the GLM-4.7 chat template accepts."""
import json
import sys

from transformers import AutoTokenizer

MP = sys.argv[1] if len(sys.argv) > 1 else "/root/hf/GLM-4.7-Flash"
tok = AutoTokenizer.from_pretrained(MP, trust_remote_code=True)

tools = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a shell command",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                       "required": ["command"]},
    },
}]

variants = {
    "A_args_dict_no_content": [
        {"role": "system", "content": "Ты пентест-агент."},
        {"role": "user", "content": "Проверь shell: echo v5-alive"},
        {"role": "assistant", "tool_calls": [
            {"type": "function",
             "function": {"name": "bash", "arguments": {"command": "echo v5-alive"}}}]},
        {"role": "tool", "name": "bash", "content": "v5-alive"},
    ],
    "B_args_dict_with_content": [
        {"role": "system", "content": "Ты пентест-агент."},
        {"role": "user", "content": "Проверь shell: echo v5-alive"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"type": "function",
             "function": {"name": "bash", "arguments": {"command": "echo v5-alive"}}}]},
        {"role": "tool", "content": "v5-alive"},
    ],
}

for name, msgs in variants.items():
    for with_tools in (True, False):
        kw = {"tools": tools} if with_tools else {}
        try:
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False, **kw)
            flag = "TOOLTOK" if ("tool_call" in text or "<|tool" in text) else "PLAIN"
            print(f"[{name}] tools={with_tools} len={len(text)} {flag}")
            print("   ", text[:500].replace("\n", "\\n"))
        except Exception as exc:
            print(f"[{name}] tools={with_tools} ERROR {type(exc).__name__}: {str(exc)[:160]}")
