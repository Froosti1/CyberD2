#!/usr/bin/env python3
"""Drop tool_calls for tools that were never offered.

The model occasionally emits `task` (and other panel tools) although the
request only advertises nine tools. The panel executes whatever name arrives,
so the shim removes those calls from the streamed delta.
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "DROP_BLOCKED" in src:
    print("already patched")
    sys.exit(0)

FUNC = '''
DROP_BLOCKED = (
    "task", "skill", "add_intel", "triage_vulnerability", "update_vrt_check",
    "todowrite", "question", "web_get_session_context", "enrich_vulnerability",
    "propose_escalation", "record_coverage_note", "tool_search", "load_tools",
    "unload_tools", "list_loaded_tools",
)


def drop_blocked_calls(tc_list):
    """Remove calls to tools that are outside the allowlist."""
    if not tc_list:
        return 0
    keep = []
    dropped = 0
    for tc in tc_list:
        fn = tc.get("function") or {}
        name = (fn.get("name") or "").strip().lower()
        if name in DROP_BLOCKED:
            dropped += 1
            continue
        keep.append(tc)
    if dropped:
        tc_list[:] = keep
        try:
            with open("/var/log/llm-tools.log", "a", encoding="utf-8") as f:
                f.write("DROPPED_BLOCKED_CALLS n=%d kept=%d\\n" % (dropped, len(keep)))
        except Exception:
            pass
    return dropped
'''

MARK = "def prune_tools(data):"
if MARK not in src:
    print("marker missing")
    sys.exit(1)
src = src.replace(MARK, FUNC + "\n\n" + MARK, 1)

OLD = "                            guard_duplicate_report(_d.get(\"tool_calls\"), data, self._tmap)\n"
NEW = (OLD +
       "                            _dropped = drop_blocked_calls(_d.get(\"tool_calls\"))\n"
       "                            if _dropped and not _d.get(\"tool_calls\") and _ch.get(\"finish_reason\") == \"tool_calls\":\n"
       "                                _ch[\"finish_reason\"] = \"stop\"\n")
if OLD not in src:
    print("call site missing")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)

shutil.copy2(P, P + ".bak-dropblocked-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched5")
