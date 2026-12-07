#!/usr/bin/env python3
"""Hard stop: once the guard trips, no tool call leaves the shim.

Removing `tools` alone is not enough - a fine-tuned model keeps emitting
report_vulnerability from memory, the fuse rewrites it to bash and the loop
never ends. When the guard trips the shim now drops every tool call and, if
the model produced no prose, closes the turn with a short notice.
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "_STRIP_ACTIVE" in src:
    print("already patched")
    sys.exit(0)

# 1. mark the request as stripped
OLD_FLAG = '''    data.pop("tools", None)
    data.pop("tool_choice", None)
'''
NEW_FLAG = '''    _STRIP_ACTIVE[0] = True
    data.pop("tools", None)
    data.pop("tool_choice", None)
'''
if OLD_FLAG not in src:
    print("strip flag site missing")
    sys.exit(1)
src = src.replace(OLD_FLAG, NEW_FLAG, 1)

# 2. global flag + call budget helper before the class
FUNC = '''
_STRIP_ACTIVE = [False]
STOP_TEXT = ("\\u041d\\u0430\\u0445\\u043e\\u0434\\u043a\\u0430 \\u0443\\u0436\\u0435 "
             "\\u0437\\u0430\\u0440\\u0435\\u0433\\u0438\\u0441\\u0442\\u0440\\u0438\\u0440\\u043e\\u0432\\u0430\\u043d\\u0430; "
             "\\u0438\\u043d\\u0441\\u0442\\u0440\\u0443\\u043c\\u0435\\u043d\\u0442\\u044b "
             "\\u043e\\u0442\\u043a\\u043b\\u044e\\u0447\\u0435\\u043d\\u044b, \\u0444\\u0438\\u043d\\u0430\\u043b\\u044c\\u043d\\u044b\\u0439 "
             "\\u043e\\u0442\\u0447\\u0451\\u0442 \\u0441\\u0444\\u043e\\u0440\\u043c\\u0438\\u0440\\u043e\\u0432\\u0430\\u043d \\u0432\\u044b\\u0448\\u0435.")

MAX_TOOL_RESULTS = 45


def over_budget(data):
    msgs = data.get("messages")
    if not isinstance(msgs, list):
        return False
    n = sum(1 for m in msgs if isinstance(m, dict) and m.get("role") == "tool")
    if n >= MAX_TOOL_RESULTS:
        try:
            with open("/var/log/llm-tools.log", "a", encoding="utf-8") as f:
                f.write("OVER_BUDGET results=%d\\n" % n)
        except Exception:
            pass
        return True
    return False
'''

MARK = "class Handler(http.server.BaseHTTPRequestHandler):"
src = src.replace(MARK, FUNC + "\n\n" + MARK, 1)

# 3. reset flag per request
INIT_OLD = "        self._tc_acc = {}\n"
INIT_NEW = "        self._tc_acc = {}\n        _STRIP_ACTIVE[0] = False\n"
if INIT_OLD not in src:
    print("init site missing")
    sys.exit(1)
src = src.replace(INIT_OLD, INIT_NEW, 1)

# 4. budget check next to the strip call
CALL_OLD = "                    strip_tools_after_success(data)\n"
CALL_NEW = ("                    strip_tools_after_success(data)\n"
            "                    if over_budget(data):\n"
            "                        _STRIP_ACTIVE[0] = True\n"
            "                        data.pop(\"tools\", None)\n")
if CALL_OLD not in src:
    print("call site missing")
    sys.exit(1)
src = src.replace(CALL_OLD, CALL_NEW, 1)

# 5. drop every tool call while the guard is active
EMIT_OLD = '''                                if _list:
                                    _d["tool_calls"] = _list
                                    _ch["delta"] = _d
                                    self._tc_seen = True
                                    _ch["finish_reason"] = "tool_calls"
'''
EMIT_NEW = '''                                if _list and _STRIP_ACTIVE[0]:
                                    try:
                                        with open("/var/log/llm-tools.log", "a", encoding="utf-8") as _f:
                                            _f.write("HARD_STOP_DROP n=%d\\n" % len(_list))
                                    except Exception:
                                        pass
                                    _list = []
                                if _list:
                                    _d["tool_calls"] = _list
                                    _ch["delta"] = _d
                                    self._tc_seen = True
                                    _ch["finish_reason"] = "tool_calls"
                                elif _STRIP_ACTIVE[0]:
                                    if not (_d.get("content") or "").strip():
                                        _d["content"] = STOP_TEXT
                                        _ch["delta"] = _d
                                    _ch["finish_reason"] = "stop"
'''
if EMIT_OLD not in src:
    print("emit site missing")
    sys.exit(1)
src = src.replace(EMIT_OLD, EMIT_NEW, 1)

shutil.copy2(P, P + ".bak-hardstop-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched9")
