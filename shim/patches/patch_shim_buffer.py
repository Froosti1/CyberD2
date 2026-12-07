#!/usr/bin/env python3
"""Buffer streamed tool_calls and emit them once, complete.

Argument fragments arrive in separate deltas, so any per-delta rewrite is lost
when the next fragment is appended. Buffering lets the shim normalise the full
JSON before the panel sees it (description defaults, report args, blocked
tools, duplicate fuse).
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "_tc_acc" in src:
    print("already patched")
    sys.exit(0)

OLD = '''                            _d = _ch.get("delta") or {}
                            _hook_err = ""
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
                            if _d.get("tool_calls"):
                                self._tc_seen = True
                            _c = _d.get("content")
                            if isinstance(_c, str) and _c:
                                self._buf.append(_c)
'''

NEW = '''                            _d = _ch.get("delta") or {}
                            _tcs = _d.get("tool_calls")
                            if _tcs:
                                for _tc_in in _tcs:
                                    _idx = _tc_in.get("index", 0)
                                    _slot = self._tc_acc.get(_idx)
                                    if _slot is None:
                                        _slot = {"id": "", "type": "function",
                                                 "function": {"name": "", "arguments": ""}}
                                        self._tc_acc[_idx] = _slot
                                    if _tc_in.get("id"):
                                        _slot["id"] = _tc_in["id"]
                                    _fn_in = _tc_in.get("function") or {}
                                    if _fn_in.get("name"):
                                        _slot["function"]["name"] = _fn_in["name"]
                                    if _fn_in.get("arguments"):
                                        _slot["function"]["arguments"] += _fn_in["arguments"]
                                _d.pop("tool_calls", None)
                            _c = _d.get("content")
                            if isinstance(_c, str) and _c:
                                self._buf.append(_c)
                            if _ch.get("finish_reason") and self._tc_acc:
                                _list = [self._tc_acc[_k] for _k in sorted(self._tc_acc)]
                                self._tc_acc = {}
                                for _n, _slot in enumerate(_list):
                                    _slot["index"] = _n
                                    if not _slot.get("id"):
                                        _slot["id"] = "call_shim_%d" % _n
                                _hook_err = ""
                                try:
                                    fill_tool_defaults(_list, self._tmap)
                                except Exception as _exc:
                                    _hook_err += " fill:%s" % _exc
                                _dropped = drop_blocked_calls(_list)
                                try:
                                    repair_report_args(_list, data)
                                except Exception as _exc:
                                    _hook_err += " repair:%s" % _exc
                                try:
                                    guard_duplicate_report(_list, data, self._tmap)
                                except Exception as _exc:
                                    _hook_err += " guard:%s" % _exc
                                if _hook_err:
                                    try:
                                        with open("/var/log/llm-tools.log", "a", encoding="utf-8") as _f:
                                            _f.write("HOOK_ERR%s\\n" % _hook_err)
                                    except Exception:
                                        pass
                                if _list:
                                    _d["tool_calls"] = _list
                                    self._tc_seen = True
                                    _ch["finish_reason"] = "tool_calls"
'''

if OLD not in src:
    print("stream block not found")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)

INIT_OLD = "        self._tc_seen = False\n"
INIT_NEW = "        self._tc_seen = False\n        self._tc_acc = {}\n"
if INIT_OLD not in src:
    print("init site missing")
    sys.exit(1)
src = src.replace(INIT_OLD, INIT_NEW, 1)

shutil.copy2(P, P + ".bak-buffer-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched7")
