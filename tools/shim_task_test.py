#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit check of the shim's response-side rewrite, without touching the service.

Question: if the model emits a `task` call (native tool_calls, not text), does
the deployed shim really convert it before the panel can register it?
"""
import importlib.util
import json

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)


def call(name, args):
    return [{"id": "1", "type": "function",
             "function": {"name": name, "arguments": json.dumps(args)}}]


cases = [("task", {"description": "Inspect /search",
                   "subagent_type": "wstg-input-validation"}),
         ("hackbrowser", {"url": "http://127.0.0.1:8080/"}),
         ("bash", {"command": "id", "description": "whoami"})]

for name, args in cases:
    tc = call(name, args)
    try:
        shim.fill_tool_defaults(tc, shim.effective_tmap({}))
    except Exception as exc:                      # noqa: BLE001
        print(f"{name}: EXC {exc}")
        continue
    got = (tc[0].get("function") or {}).get("name")
    argv = (tc[0].get("function") or {}).get("arguments")
    print(f"{name} -> {got} :: {str(argv)[:110]}")
