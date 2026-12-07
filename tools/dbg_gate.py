import importlib.util

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

shim._CMD_COUNTS.clear()
shim._BASH_BLOCKED_KEYS.clear()

USER = {"role": "user", "content": "M"}
msgs = [USER,
        {"role": "assistant", "content": "",
         "tool_calls": [{"type": "function",
                         "function": {"name": "bash",
                                      "arguments": {"command": "nmap -p 80 10.0.0.1",
                                                    "description": "x"}}}]}]
data = {"tools": [{"function": {"name": "bash"}}], "messages": []}

for i in range(3):
    shim._dedupe_gate(data, msgs)
    print(f"iter{i+1}: counters={shim._CMD_COUNTS} blocked={shim._BASH_BLOCKED_KEYS}")
