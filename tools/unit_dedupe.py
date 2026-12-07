import importlib.util
import sys

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

MISSION = "Миссия: повторять одну команду."
USER = {"role": "user", "content": MISSION}


def make_msgs():
    return [USER,
            {"role": "assistant", "content": "",
             "tool_calls": [{"type": "function",
                             "function": {"name": "bash",
                                          "arguments": {"command": "echo LOOP",
                                                        "description": "повтор"}}}]}]


def make_data():
    return {"tools": [{"type": "function",
                       "function": {"name": "bash", "description": "shell",
                                    "parameters": {"type": "object"}}},
                      {"type": "function",
                       "function": {"name": "report_vulnerability", "description": "report",
                                    "parameters": {"type": "object"}}}],
            "messages": []}

# simulate 4 sequential requests, each adding one more identical bash call
shim._CMD_COUNTS.clear()
shim._BASH_BLOCKED_KEYS.clear()
results = []
for i in range(1, 5):
    data = make_data()
    msgs = make_msgs()
    shim._enforce_blocks(data, msgs)
    shim._dedupe_gate(data, msgs)
    names = [t["function"]["name"] for t in data["tools"]]
    results.append("bash" not in names)
    print(f"request {i}: tools={names} {'<- bash withdrawn' if 'bash' not in names else ''}")

# the gate fires at request 3 (cumulative count 3) and STAYS withdrawn at 4
assert results[2] is True, "gate must fire by request 3"
assert results[3] is True, "bash must STAY withdrawn on request 4"

# expiry: after BLOCK_TTL, a new run of the same mission prompt gets bash back
import time as _t
for k in list(shim._BASH_BLOCKED_KEYS):
    shim._BASH_BLOCKED_KEYS[k] = _t.time() - shim.BLOCK_TTL - 10
data = make_data()
msgs = make_msgs()
shim._enforce_blocks(data, msgs)
names = [t["function"]["name"] for t in data["tools"]]
assert "bash" in names, "block must expire after TTL"
print("request after TTL: tools=" + str(names) + " <- bash restored")

# response-level strip: while blocked, bash calls in the MODEL REPLY are removed
_key = shim._session_key(make_msgs())
shim._BASH_BLOCKED_KEYS[_key] = _t.time()  # block explicitly
reply_calls = [{"function": {"name": "bash", "arguments": {"command": "echo AGAIN"}}},
               {"function": {"name": "report_vulnerability", "arguments": {}}}]
stripped = shim.strip_blocked_bash(reply_calls, {"messages": make_msgs()})
assert [t["function"]["name"] for t in stripped] == ["report_vulnerability"], stripped
print("response-level strip: bash removed from model reply, report kept")
print("UNIT TEST PASS: cross-request dedupe fires at 3 repeats, persists, expires, strips replies")
