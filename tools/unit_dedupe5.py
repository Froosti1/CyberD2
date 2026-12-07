import importlib.util

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

shim._CMD_COUNTS.clear()
shim._BASH_BLOCKED_KEYS.clear()
shim._GLOBAL_BLOCKED.clear()
shim._GLOBAL_COUNTS.clear()

MSG = {"messages": [{"role": "user", "content": "M"}]}
CMD = "python3 /root/evidence_ingest.py sid 'a' 'b' m"


def calls(n):
    return [{"function": {"name": "bash", "arguments": {"command": CMD, "description": "x"}}}] * n


# single-turn storm: 40 copies -> 2 kept
kept, removed = shim.strip_blocked_bash(calls(40), MSG)
assert removed == 38 and len(kept) == 2, (removed, len(kept))
print("1. single-turn storm -> 2 kept: OK")

# next response with 2 copies of the SAME command -> all stripped
kept, removed = shim.strip_blocked_bash(calls(2), MSG)
assert removed == 2 and kept == [], (removed, len(kept))
print("2. already-blocked command -> all copies stripped: OK")

# different command passes
kept, removed = shim.strip_blocked_bash(
    [{"function": {"name": "bash", "arguments": {"command": "curl -s http://127.0.0.1:8080/"}}}], MSG)
assert removed == 0 and len(kept) == 1
print("3. different command passes: OK")

# cross-response accumulation: 2+2 copies of a new command across responses
CMD2 = "nmap -p 80 10.0.0.1"
k1, r1 = shim.strip_blocked_bash(
    [{"function": {"name": "bash", "arguments": {"command": CMD2, "description": "x"}}}] * 2, MSG)
assert r1 == 0 and len(k1) == 2
k2, r2 = shim.strip_blocked_bash(
    [{"function": {"name": "bash", "arguments": {"command": CMD2, "description": "x"}}}] * 2, MSG)
assert r2 == 2 and len(k2) == 0, (r2, len(k2))
print("4. cross-response accumulation blocks at total>=3: OK")

print("UNIT TEST PASS: window-independent repeat blocking")
