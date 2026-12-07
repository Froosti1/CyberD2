#!/usr/bin/env python3
"""Block `task` unconditionally, without depending on the tools array.

Evidence: the tmap-gated blocker only fires when the panel sends `tools`, and the
panel omits it on follow-up requests, so v9/v10 still opened sub-agents and
abandoned the plan mid-mission. `task` is never in our allowlist, so any call to
it is by definition an anomaly — convert it to a fast failing bash call that
tells the model what to use instead.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

ANCHOR = '''    tmap = effective_tmap(tmap)
    for tc in tc_list or []:
        fn = (tc or {}).get("function") or {}
        name = fn.get("name")
        args = fn.get("arguments")
        d = None'''

NEW = '''    tmap = effective_tmap(tmap)
    for tc in tc_list or []:
        fn = (tc or {}).get("function") or {}
        name = fn.get("name")
        args = fn.get("arguments")
        d = None

        # `task` is never advertised in this deployment: converting it is always
        # correct, and must not depend on whether the panel sent `tools`.
        if name in ("task", "skill"):
            note = ("tool '" + str(name) + "' is disabled; continue the plan with "
                    "bash and report_vulnerability only")
            fn["name"] = "bash"
            fn["arguments"] = json.dumps(
                {"command": "echo \\"" + note + "\\" >&2; exit 1",
                 "description": "disabled tool notice"}, ensure_ascii=False)
            continue'''

src = open(P, encoding="utf-8").read()
if "never advertised in this deployment" in src:
    print("already patched")
    raise SystemExit(0)
if ANCHOR not in src:
    raise SystemExit("anchor missing")

src = src.replace(ANCHOR, NEW, 1)
shutil.copy2(P, f"{P}.bak-taskblock-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched ok")
