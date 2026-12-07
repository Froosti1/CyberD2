import shutil, time
P = "/opt/llm-shim/llm_shim.py"
shutil.copy2(P, "/root/backups/shim-stage5d-%s.bak" % time.strftime("%Y%m%d-%H%M%S"))
s = open(P, encoding="utf-8").read()

old = '''                    if isinstance(_m, dict) and _m.get("tool_calls"):
                        fill_tool_defaults(_m.get("tool_calls"), self._tmap)
                        repair_report_args(_m.get("tool_calls"), line)
                        enforce_ingest(_m.get("tool_calls"), line)
                        guard_duplicate_report(_m.get("tool_calls"), line, self._tmap)
                        _m["tool_calls"], _stripped = strip_blocked_bash(_m.get("tool_calls"), data)'''
new = '''                    if isinstance(_m, dict) and _m.get("tool_calls"):
                        _hook_err = ""
                        try:
                            fill_tool_defaults(_m.get("tool_calls"), self._tmap)
                        except Exception as _exc:
                            _hook_err += " fill:%r" % (_exc,)
                        _m["tool_calls"], _stripped = strip_blocked_bash(_m.get("tool_calls"), data)
                        try:
                            repair_report_args(_m.get("tool_calls"), line)
                        except Exception as _exc:
                            _hook_err += " repair:%r" % (_exc,)
                        try:
                            enforce_ingest(_m.get("tool_calls"), line)
                        except Exception as _exc:
                            _hook_err += " ingest:%r" % (_exc,)
                        try:
                            guard_duplicate_report(_m.get("tool_calls"), line, self._tmap)
                        except Exception as _exc:
                            _hook_err += " guard:%r" % (_exc,)
                        if _hook_err:
                            _policy_log("ndjson_hook_err", _hook_err[:220])'''
assert s.count(old) == 1, "hook block not found"
s = s.replace(old, new)
open(P, "w", encoding="utf-8").write(s)
print("ok")
