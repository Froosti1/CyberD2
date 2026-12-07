#!/usr/bin/env python3
"""Fix SSE framing for the synthetic tool_call chunk: the event must be
terminated by a blank line, otherwise it merges with the next 'data:' event and
the client fails with AI_JSONParseError."""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

OLD = '''_s = ("data: " + json.dumps(_syn, ensure_ascii=False) + "\\n").encode("utf-8")'''
NEW = '''_s = ("data: " + json.dumps(_syn, ensure_ascii=False) + "\\n\\n").encode("utf-8")'''

with open(P, encoding="utf-8") as f:
    src = f.read()

if NEW in src:
    print("already patched")
    raise SystemExit(0)
if OLD not in src:
    raise SystemExit("anchor missing")

shutil.copy2(P, f"{P}.bak-fence3-{time.strftime('%H%M%S')}")
src = src.replace(OLD, NEW, 1)
with open(P, "w", encoding="utf-8") as f:
    f.write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched ok")
