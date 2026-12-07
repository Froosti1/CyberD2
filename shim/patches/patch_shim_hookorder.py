#!/usr/bin/env python3
"""Run the blocked-call drop first and isolate every response hook.

The per-chunk handler wraps all hooks in one try/except, so an exception in
repair_report_args silently skipped the drop and forwarded the raw chunk.
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "HOOK_ERR" in src:
    print("already patched")
    sys.exit(0)

OLD = '''                            fill_tool_defaults(_d.get("tool_calls"), self._tmap)
                            repair_report_args(_d.get("tool_calls"), data)
                            guard_duplicate_report(_d.get("tool_calls"), data, self._tmap)
                            _dropped = drop_blocked_calls(_d.get("tool_calls"))
                            if _dropped and not _d.get("tool_calls") and _ch.get("finish_reason") == "tool_calls":
                                _ch["finish_reason"] = "stop"
'''

NEW = '''                            _hook_err = ""
                            try:
                                fill_tool_defaults(_d.get("tool_calls"), self._tmap)
                            except Exception as _exc:
                                _hook_err += " fill:%s" % _exc
                            _dropped = drop_blocked_calls(_d.get("tool_calls"))
                            if _dropped and not _d.get("tool_calls") and _ch.get("finish_reason") == "tool_calls":
                                _ch["finish_reason"] = "stop"
                            try:
                                repair_report_args(_d.get("tool_calls"), data)
                            except Exception as _exc:
                                _hook_err += " repair:%s" % _exc
                            try:
                                guard_duplicate_report(_d.get("tool_calls"), data, self._tmap)
                            except Exception as _exc:
                                _hook_err += " guard:%s" % _exc
                            if _hook_err:
                                try:
                                    with open("/var/log/llm-tools.log", "a", encoding="utf-8") as _f:
                                        _f.write("HOOK_ERR%s\\n" % _hook_err)
                                except Exception:
                                    pass
'''

if OLD not in src:
    print("target block not found")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)
shutil.copy2(P, P + ".bak-hookorder-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched6")
