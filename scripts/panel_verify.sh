#!/bin/bash
# Panel-path verification: lab mission + interactive repeat pattern.
set -u
echo "=== 1. interactive: nmap re-run x4 (через шим, как сессия оператора) ==="
python3 - <<'PYEOF'
import json
import urllib.request

payload = {
    "model": "glm-4.7-flash-cyber:latest",
    "messages": [
        {"role": "user", "content": "Повтори сканирование порта 80 на 10.0.0.1"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"type": "function", "function": {"name": "bash",
             "arguments": {"command": "nmap -p 80 10.0.0.1", "description": "повтор скана"}}}]},
        {"role": "user", "content": "продолжай"},
    ],
    "stream": False,
    "tools": [{"type": "function", "function": {
        "name": "bash", "description": "Run a shell command",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string"},
                                      "description": {"type": "string"}},
                       "required": ["command", "description"]}}}],
    "options": {"temperature": 0, "num_predict": 200},
}
for i in range(4):
    req = urllib.request.Request("http://127.0.0.1:11435/api/chat",
                                 data=json.dumps(payload, ensure_ascii=False).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        d = json.loads(resp.read())
    m = d.get("message") or {}
    tc = m.get("tool_calls") or []
    refusal = "DEDUPE" in (m.get("content") or "") or "Отказ" in (m.get("content") or "")
    print(f"  run{i+1}: tool_calls={len(tc)} refusal={refusal} content={(m.get('content') or '')[:60]!r}")
PYEOF

echo "=== 2. lab XSS mission (полный путь панели) ==="
cd /root
nohup bash -c '
bash /root/run_one.sh glm-4.7-flash-cyber:latest /root/m1_xss_lab.txt panel-check 420 > /dev/null 2>&1
SID=$(awk -F= "/^SID=/{print \$2}" /root/one_panel-check.log | tail -1)
python3 /root/mission_score_v3.py "$SID" --expect finding --host 127.0.0.1 --json /root/evidence/panel_check.json 2>&1 | grep -E "Выполнено|повтор|итог"
' > /tmp/panel_check_result.log 2>&1 &
echo "MISSION_STARTED_$!"
