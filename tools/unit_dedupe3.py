import importlib.util

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

shim._CMD_COUNTS.clear()
shim._BASH_BLOCKED_KEYS.clear()
shim._GLOBAL_BLOCKED.clear()

MISSION = "Миссия: проверка портов."
USER = {"role": "user", "content": MISSION}


def msgs(cmd):
    return [USER, {"role": "assistant", "content": "",
                   "tool_calls": [{"type": "function",
                                   "function": {"name": "bash",
                                                "arguments": {"command": cmd,
                                                              "description": "x"}}}]}]


data = {"tools": [{"function": {"name": "bash"}}], "messages": []}

for i in range(3):
    shim._dedupe_gate(data, msgs("nmap -p 80 10.0.0.1"))
assert "nmap -p 80 10.0.0.1" in shim._GLOBAL_BLOCKED
print("1. gate records the command globally: OK")

# the strip now works even with a DIFFERENT session key (windowed history)
other_msgs = [{"role": "user", "content": "продолжай"},
              {"role": "assistant", "content": "",
               "tool_calls": [{"type": "function",
                               "function": {"name": "bash",
                                            "arguments": {"command": "nmap -p 80 10.0.0.1",
                                                          "description": "x"}}}]}]
kept, removed = shim.strip_blocked_bash(
    [{"function": {"name": "bash", "arguments": {"command": "nmap -p 80 10.0.0.1"}}}],
    {"messages": other_msgs})
assert removed == 1 and kept == []
print("2. blocked command stripped regardless of session key: OK")

kept, removed = shim.strip_blocked_bash(
    [{"function": {"name": "bash", "arguments": {"command": "curl -s http://127.0.0.1:8080/"}}}],
    {"messages": other_msgs})
assert removed == 0 and len(kept) == 1
print("3. different command passes: OK")

print("UNIT TEST PASS: global per-command dedupe")
