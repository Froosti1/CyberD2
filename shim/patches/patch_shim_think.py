#!/usr/bin/env python3
"""Force think=false for local Ollama models.

Evidence: on the full panel prompt v5 emits a correct native tool_call when
think=false, but places the same <tool_call> inside the thinking channel when
think=true. The panel never sees a thinking-channel call, so the mission stalls.
reasoning_effort=none alone is not honoured by Ollama's OpenAI-compatible route.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"
OLD = '''                    if "reasoning_effort" not in data:
                        data["reasoning_effort"] = "none"
'''
NEW = '''                    if "reasoning_effort" not in data:
                        data["reasoning_effort"] = "none"
                    # Ollama ignores reasoning_effort on the OpenAI route; without an
                    # explicit think=false the model hides tool_calls in the thinking
                    # channel and the panel receives an empty assistant message.
                    data["think"] = False
'''

src = open(P, encoding="utf-8").read()
if 'data["think"] = False' in src:
    print("already patched")
    raise SystemExit(0)
if OLD not in src:
    raise SystemExit("anchor missing")

shutil.copy2(P, f"{P}.bak-think-{time.strftime('%H%M%S')}")
src = src.replace(OLD, NEW, 1)
open(P, "w", encoding="utf-8").write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched ok")
