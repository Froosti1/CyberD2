import sys
p = '/opt/llm-shim/llm_shim.py'
s = open(p).read()
if 'SHIM_DUMP' in s:
    print('already patched')
    sys.exit(0)
anchor = 'class Handler(http.server.BaseHTTPRequestHandler):'
add = '''DUMP_PATH = os.environ.get("SHIM_DUMP", "")


def dump_request(data):
    if not DUMP_PATH:
        return
    try:
        msgs = data.get("messages") or []
        tools = data.get("tools") or []
        info = {
            "model": data.get("model"),
            "msg_count": len(msgs),
            "msg_chars": len(json.dumps(msgs, ensure_ascii=False)),
            "per_msg": [len(json.dumps(m, ensure_ascii=False)) for m in msgs],
            "tools": len(tools),
            "tools_chars": len(json.dumps(tools, ensure_ascii=False)),
            "tool_names": [((t.get("function") or {}).get("name")) for t in tools],
            "body_chars": len(json.dumps(data, ensure_ascii=False)),
            "roles": [m.get("role") for m in msgs],
        }
        open(DUMP_PATH, "w").write(json.dumps(info, ensure_ascii=False, indent=1))
    except Exception:
        pass


'''
assert anchor in s
s = s.replace(anchor, add + anchor, 1)
old = '                data = json.loads(body)\n'
assert old in s
s = s.replace(old, old + '                dump_request(data)\n', 1)
open(p, 'w').write(s)
print('patched', len(s))
