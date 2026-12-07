import shutil, time
P = "/opt/llm-shim/llm_shim.py"
shutil.copy2(P, "/root/backups/shim-dbg2-%s.bak" % time.strftime("%Y%m%d-%H%M%S"))
s = open(P, encoding="utf-8").read()

a1 = '''                    new_body = json.dumps(data, ensure_ascii=False).encode()'''
b1 = '''                    try:
                        _u = [str(_x.get("content") or "")[:60].replace("\\n", " ")
                              for _x in (data.get("messages") or [])
                              if isinstance(_x, dict) and _x.get("role") == "user"]
                        _policy_log("req_mission", "mission=%s nmsg=%d user=%r" %
                                    (_is_mission(data.get("messages") or []),
                                     len(data.get("messages") or []), (_u[:2] if _u else [])))
                    except Exception as _e:
                        _policy_log("req_mission_err", repr(_e)[:80])
                    new_body = json.dumps(data, ensure_ascii=False).encode()'''
assert s.count(a1) == 1
s = s.replace(a1, b1)

a2 = '''                    _m = obj.get("message")
                    if isinstance(_m, dict) and _m.get("tool_calls"):'''
b2 = '''                    _m = obj.get("message")
                    _policy_log("ndjson_seen", "type=%s tc=%s" %
                                (type(_m).__name__,
                                 len((_m or {}).get("tool_calls") or []) if isinstance(_m, dict) else -1))
                    if isinstance(_m, dict) and _m.get("tool_calls"):'''
assert s.count(a2) == 1
s = s.replace(a2, b2)

open(P, "w", encoding="utf-8").write(s)
print("ok")
