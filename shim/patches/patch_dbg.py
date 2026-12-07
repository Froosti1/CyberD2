import shutil, time
P = "/opt/llm-shim/llm_shim.py"
shutil.copy2(P, "/root/backups/shim-dbg-%s.bak" % time.strftime("%Y%m%d-%H%M%S"))
s = open(P, encoding="utf-8").read()
anchor = '''    if not tool_calls:
        return tool_calls, 0
    if not _is_mission((data or {}).get("messages") or []):'''
dbg = '''    if not tool_calls:
        return tool_calls, 0
    try:
        _ms = (data or {}).get("messages") if isinstance(data, dict) else None
        _u = [str(_x.get("content") or "")[:50].replace("\\n", " ")
              for _x in (_ms or []) if isinstance(_x, dict) and _x.get("role") == "user"]
        _policy_log("strip_entry", "type=%s nmsg=%d user=%r" %
                    (type(data).__name__, len(_ms or []), (_u[:2] if _u else [])))
    except Exception as _e:
        _policy_log("strip_entry_err", repr(_e)[:90])
    if not _is_mission((data or {}).get("messages") or []):'''
assert s.count(anchor) == 1
s = s.replace(anchor, dbg)
open(P, "w", encoding="utf-8").write(s)
print("ok")
