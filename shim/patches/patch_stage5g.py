import shutil
import time

P = "/opt/llm-shim/llm_shim.py"
shutil.copy2(P, "/root/backups/shim-stage5g-%s.bak" % time.strftime("%Y%m%d-%H%M%S"))
s = open(P, encoding="utf-8").read()

old = '''        args = (tc.get("function") or {}).get("arguments") or {}
        cmd = _norm_cmd(args.get("command") if isinstance(args, dict) else "")
        if cmd:
            own[cmd] = own.get(cmd, 0) + 1'''
new = '''        args = (tc.get("function") or {}).get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        cmd = _norm_cmd(args.get("command") if isinstance(args, dict) else "")
        if cmd:
            own[cmd] = own.get(cmd, 0) + 1'''
assert s.count(old) == 1, "counting block not found"
s = s.replace(old, new)

old2 = '''        args = (tc.get("function") or {}).get("arguments") or {}
        cmd = _norm_cmd(args.get("command") if isinstance(args, dict) else "")
        if cmd in blocked:'''
new2 = '''        args = (tc.get("function") or {}).get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        cmd = _norm_cmd(args.get("command") if isinstance(args, dict) else "")
        if cmd in blocked:'''
assert s.count(old2) == 1, "strip block not found"
s = s.replace(old2, new2)

open(P, "w", encoding="utf-8").write(s)
print("ok")
