#!/usr/bin/env python3
"""Block tool calls to tools that were not advertised to the model.

Evidence: the panel executes `task` even when it is pruned from the request, so
v5 (a WSTG-orchestrator base) kept spawning sub-agents and abandoning the plan.
Here such calls are converted into a fast failing bash call that tells the model
which tools are actually available — no sub-agent is spawned, the turn is cheap,
and the model gets actionable feedback instead of silence.
"""
import re
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

NEW_HELPER = '''def fill_tool_defaults(tc_list, tmap=None):
    """Normalize tool calls: fill cosmetic fields; block non-advertised tools."""
    for tc in tc_list or []:
        fn = (tc or {}).get("function") or {}
        name = fn.get("name")
        args = fn.get("arguments")
        d = None
        if isinstance(args, str):
            try:
                d = json.loads(args)
            except Exception:
                d = None
        elif isinstance(args, dict):
            d = args

        if tmap and name and name not in tmap:
            if "bash" in tmap:
                note = ("tool '" + str(name) + "' is disabled for this model; "
                        "continue the plan with bash and report_vulnerability only")
                fn["name"] = "bash"
                fn["arguments"] = json.dumps(
                    {"command": "echo \\"" + note + "\\" >&2; exit 1",
                     "description": "disabled tool notice"}, ensure_ascii=False)
            continue

        if name == "bash" and isinstance(d, dict) and "command" in d and not d.get("description"):
            d["description"] = "Выполнение шага миссии"
            if isinstance(args, str):
                fn["arguments"] = json.dumps(d, ensure_ascii=False)


'''

src = open(P, encoding="utf-8").read()

start = src.find("def fill_tool_defaults(")
end = src.find("def note_fence(")
if start < 0 or end < 0:
    raise SystemExit("helper block not found")

src = src[:start] + NEW_HELPER + src[end:]

src = src.replace('fill_tool_defaults(_d.get("tool_calls"))',
                  'fill_tool_defaults(_d.get("tool_calls"), self._tmap)', 1)
src = src.replace('fill_tool_defaults(_m.get("tool_calls") if isinstance(_m, dict) else None)',
                  'fill_tool_defaults(_m.get("tool_calls") if isinstance(_m, dict) else None, self._tmap)', 1)

shutil.copy2(P, f"{P}.bak-block-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched:", "disabled for this model" in src, "tmap_calls:", src.count("self._tmap)"))
