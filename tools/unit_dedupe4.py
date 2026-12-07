import importlib.util

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

shim._CMD_COUNTS.clear()
shim._BASH_BLOCKED_KEYS.clear()
shim._GLOBAL_BLOCKED.clear()

# a single-turn storm: 40 identical commands in ONE response, fresh key
storm = [{"function": {"name": "bash",
                       "arguments": {"command": "python3 /root/evidence_ingest.py sid 'a' 'b' m",
                                     "description": "x"}}}] * 40
kept, removed = shim.strip_blocked_bash(storm, {"messages": [{"role": "user", "content": "M"}]})
assert removed == 38 and len(kept) == 2, (removed, len(kept))
print("1. in-response storm cut to 2 copies: OK")

# a different command still passes
kept, removed = shim.strip_blocked_bash(
    [{"function": {"name": "bash", "arguments": {"command": "curl -s http://127.0.0.1:8080/"}}}],
    {"messages": [{"role": "user", "content": "M"}]})
assert removed == 0 and len(kept) == 1
print("2. different command passes: OK")

# normal response with 2 distinct commands untouched
normal = [{"function": {"name": "bash", "arguments": {"command": "cmd one"}}},
          {"function": {"name": "bash", "arguments": {"command": "cmd two"}}}]
kept, removed = shim.strip_blocked_bash(normal, {"messages": [{"role": "user", "content": "M"}]})
assert removed == 0 and len(kept) == 2
print("3. normal response untouched: OK")

print("UNIT TEST PASS: in-response storm cut")
