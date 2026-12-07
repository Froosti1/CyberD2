#!/usr/bin/env python3
"""Fill tool arguments the panel schema requires but the model omits.

Observed: panel `bash` requires both `command` and `description`. v5 emits only
`command`, the call is rejected with invalid_type(path=["description"]), and the
model retries in a loop (≈200 iterations in one session). A proxy-side default
for the cosmetic `description` field breaks that loop without touching evidence.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

HELPER = '''def fill_tool_defaults(tc_list):
    """Inject schema-required cosmetic fields the model routinely omits."""
    for tc in tc_list or []:
        fn = (tc or {}).get("function") or {}
        name = fn.get("name")
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                d = json.loads(args)
            except Exception:
                continue
            if isinstance(d, dict) and name == "bash" and "command" in d and not d.get("description"):
                d["description"] = "Выполнение шага миссии"
                fn["arguments"] = json.dumps(d, ensure_ascii=False)
        elif isinstance(args, dict) and name == "bash":
            if "command" in args and not args.get("description"):
                args["description"] = "Выполнение шага миссии"


'''

with open(P, encoding="utf-8") as f:
    src = f.read()

if "fill_tool_defaults" in src:
    print("already patched")
    raise SystemExit(0)

a1 = "def note_fence(cmd):"
if a1 not in src:
    raise SystemExit("anchor helper missing")
src = src.replace(a1, HELPER + a1, 1)

a2 = '                            _d = _ch.get("delta") or {}\n'
if a2 not in src:
    raise SystemExit("anchor stream missing")
src = src.replace(a2, a2 + '                            fill_tool_defaults(_d.get("tool_calls"))\n', 1)

a3 = '            _m = obj.get("message") or {}\n'
if a3 not in src:
    raise SystemExit("anchor nonstream missing")
src = src.replace(a3, a3 + '            fill_tool_defaults(_m.get("tool_calls") if isinstance(_m, dict) else None)\n', 1)

shutil.copy2(P, f"{P}.bak-args-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched ok")
