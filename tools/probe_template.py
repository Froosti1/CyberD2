#!/usr/bin/env python3
"""Check whether the GLM-4.7 tokenizer chat template can render native tool calls."""
import json
import sys

from transformers import AutoTokenizer

MP = sys.argv[1] if len(sys.argv) > 1 else "/root/models/GLM-4.7-Flash"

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

messages = [
    {"role": "system", "content": "Ты пентест-агент."},
    {"role": "user", "content": "Проверь, что shell работает: echo v5-alive"},
    {"role": "assistant", "content": "", "tool_calls": [
        {"type": "function", "function": {"name": "bash", "arguments": json.dumps({"command": "echo v5-alive"})}}
    ]},
    {"role": "tool", "content": "v5-alive"},
]

for kw in ({"tools": tools}, {}):
    try:
        text = tok.apply_chat_template(messages, tokenize=False,
                                       add_generation_prompt=False, **kw)
        print("--- tools_kwarg:", bool(kw), "len:", len(text))
        print(text[:900].replace("\n", "\\n")[:900])
        print("HAS_TOOL_TOKEN:", ("tool_call" in text) or ("<|tool" in text))
    except Exception as exc:
        print("--- tools_kwarg:", bool(kw), "ERROR:", type(exc).__name__, str(exc)[:300])
