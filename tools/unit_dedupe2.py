import importlib.util
import sys
import time as _t

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

MISSION = "Миссия: проверять порты."
USER = {"role": "user", "content": MISSION}


def make_msgs(cmd):
    return [USER,
            {"role": "assistant", "content": "",
             "tool_calls": [{"type": "function",
                             "function": {"name": "bash",
                                          "arguments": {"command": cmd,
                                                        "description": "проверка"}}}]}]


def make_data():
    return {"tools": [{"type": "function",
                       "function": {"name": "bash", "description": "shell",
                                    "parameters": {"type": "object"}}},
                      {"type": "function",
                       "function": {"name": "report_vulnerability", "description": "report",
                                    "parameters": {"type": "object"}}}],
            "messages": []}


shim._CMD_COUNTS.clear()
shim._BASH_BLOCKED_KEYS.clear()

# 3 repeats of nmap -p 80 -> gate records the command
for i in range(3):
    data = make_data()
    msgs = make_msgs("nmap -p 80 10.0.0.1")
    shim._dedupe_gate(data, msgs)
    names = [t["function"]["name"] for t in data["tools"]]
    assert "bash" in names, "tools list must stay intact (per-command blocking)"

key = shim._session_key([USER])
assert shim._blocked_commands(key) is not None
print("1. gate recorded the repeated command; tools list intact: OK")

# the SAME command in a reply is stripped
same = [{"function": {"name": "bash", "arguments": {"command": "nmap -p 80 10.0.0.1"}}}]
kept, removed = shim.strip_blocked_bash(same, {"messages": make_msgs("nmap -p 80 10.0.0.1")})
assert removed == 1 and kept == [], (kept, removed)
print("2. repeated command stripped from reply: OK")

# a DIFFERENT command passes through
diff = [{"function": {"name": "bash", "arguments": {"command": "nmap -p 443 10.0.0.1"}}},
        {"function": {"name": "report_vulnerability", "arguments": {}}}]
kept, removed = shim.strip_blocked_bash(diff, {"messages": make_msgs("nmap -p 80 10.0.0.1")})
assert removed == 0 and len(kept) == 2, (kept, removed)
print("3. different command and other tools pass through: OK")

# TTL expiry
for k in list(shim._BASH_BLOCKED_KEYS):
    shim._BASH_BLOCKED_KEYS[k]["ts"] = _t.time() - shim.BLOCK_TTL - 10
assert shim._blocked_commands(key) is None
kept, removed = shim.strip_blocked_bash(same, {"messages": make_msgs("nmap -p 80 10.0.0.1")})
assert removed == 0
print("4. TTL expiry unblocks the command: OK")

print("UNIT TEST PASS: per-command dedupe (block one, allow the rest)")
