import importlib.util

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

shim._CMD_COUNTS.clear()
shim._BASH_BLOCKED_KEYS.clear()
shim._GLOBAL_BLOCKED.clear()
shim._GLOBAL_COUNTS.clear()

MISSION_MSGS = [{"role": "user", "content": "Миссия: подтвердить XSS на http://127.0.0.1:8080"}]
FREE_MSGS = [{"role": "user", "content": "Просканируй 10.0.0.1 ещё раз"}]

CMD = "nmap -p 80 10.0.0.1"


def calls(n):
    return [{"function": {"name": "bash", "arguments": {"command": CMD, "description": "x"}}}] * n


# 1. interactive session: repeated commands pass freely
for i in range(4):
    kept, removed = shim.strip_blocked_bash(calls(1), {"messages": FREE_MSGS})
    assert removed == 0 and len(kept) == 1, (i, removed, len(kept))
print("1. interactive session: repeated nmap passes 4x: OK")

# 2. interactive session: no dedupe directive
data = {"tools": [{"function": {"name": "bash"}}], "messages": []}
for i in range(3):
    shim._dedupe_gate(data, list(FREE_MSGS))
assert not any("DEDUPE" in str(m.get("content")) for m in FREE_MSGS)
print("2. interactive session: no dedupe directives: OK")

# 3. mission session: storm still cut
kept, removed = shim.strip_blocked_bash(calls(40), {"messages": MISSION_MSGS})
assert removed == 38 and len(kept) == 2, (removed, len(kept))
print("3. mission session: storm cut to 2: OK")

# 4. mission session: blocking persists across responses
k1, r1 = shim.strip_blocked_bash(calls(1), {"messages": MISSION_MSGS})
k2, r2 = shim.strip_blocked_bash(calls(1), {"messages": MISSION_MSGS})
assert r1 == 1 and r2 == 1 and k1 == [] and k2 == [], (r1, r2)
print("4. mission session: blocking persists: OK")

print("UNIT TEST PASS: mission-only loop protection")
