#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 5c: wire dedupe into the panel's real route (/v1 SSE) and fix the
non-streaming path that passed the upstream response instead of the request."""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"
BAK = "/root/backups/shim-stage5c-%s.bak" % time.strftime("%Y%m%d-%H%M%S")

src = open(P, encoding="utf-8").read()
shutil.copy2(P, BAK)

# --- fix 1: non-streaming path used response bytes as if they were the request
old_ns = '''        data = resp.read()
        try:
            obj = json.loads(data)
            fix_payload(obj)
            _m = obj.get("message") or {}
            fill_tool_defaults(_m.get("tool_calls") if isinstance(_m, dict) else None, self._tmap)
            repair_report_args(_m.get("tool_calls") if isinstance(_m, dict) else None, data)
            enforce_ingest(_m.get("tool_calls") if isinstance(_m, dict) else None, data)
            guard_duplicate_report(_m.get("tool_calls") if isinstance(_m, dict) else None, data, self._tmap)
            if isinstance(_m, dict):
                _m["tool_calls"], _stripped = strip_blocked_bash(_m.get("tool_calls"), data)'''
new_ns = '''        _req_data = data
        data = resp.read()
        try:
            obj = json.loads(data)
            fix_payload(obj)
            _m = obj.get("message") or {}
            fill_tool_defaults(_m.get("tool_calls") if isinstance(_m, dict) else None, self._tmap)
            repair_report_args(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data)
            enforce_ingest(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data)
            guard_duplicate_report(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data, self._tmap)
            if isinstance(_m, dict):
                _m["tool_calls"], _stripped = strip_blocked_bash(_m.get("tool_calls"), _req_data)'''
assert src.count(old_ns) == 1, "non-stream block not found exactly once"
src = src.replace(old_ns, new_ns)

# --- fix 2: SSE (panel) route never called the dedupe gate
old_sse = '''                                try:
                                    enforce_ingest(_list, data)
                                    guard_duplicate_report(_list, data, self._tmap)
                                except Exception as _exc:
                                    _hook_err += " guard:%s" % _exc
'''
new_sse = '''                                try:
                                    enforce_ingest(_list, data)
                                    guard_duplicate_report(_list, data, self._tmap)
                                except Exception as _exc:
                                    _hook_err += " guard:%s" % _exc
                                _dedup_n = 0
                                try:
                                    _list, _dedup_n = strip_blocked_bash(_list, data)
                                except Exception as _exc:
                                    _hook_err += " dedupe:%s" % _exc
'''
assert src.count(old_sse) == 1, "sse anchor not found exactly once"
src = src.replace(old_sse, new_sse)

old_guard = '''                                if _list and _strip_on():
                                    try:
                                        with open("/var/log/llm-tools.log", "a", encoding="utf-8") as _f:
                                            _f.write("HARD_STOP_DROP n=%d\\n" % len(_list))
                                    except Exception:
                                        pass
                                    _list = []
'''
new_guard = '''                                if _list and (_strip_on() or _dedup_n):
                                    try:
                                        with open("/var/log/llm-tools.log", "a", encoding="utf-8") as _f:
                                            _f.write("HARD_STOP_DROP n=%d dedupe=%d\\n" % (len(_list), _dedup_n))
                                    except Exception:
                                        pass
                                    _list = []
'''
assert src.count(old_guard) == 1, "hard-stop block not found exactly once"
src = src.replace(old_guard, new_guard)

old_elif = '''                                elif _strip_on():
                                    if not (_d.get("content") or "").strip():'''
new_elif = '''                                elif _strip_on() or _dedup_n:
                                    if not (_d.get("content") or "").strip():'''
assert src.count(old_elif) == 1, "elif strip not found exactly once"
src = src.replace(old_elif, new_elif)

open(P, "w", encoding="utf-8").write(src)
print("patched", P, "backup", BAK)
