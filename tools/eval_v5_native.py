#!/usr/bin/env python3
"""Check whether a model emits NATIVE tool_calls under the real panel prompt.

Calls Ollama directly (11434), bypassing the shim bridge, so a fenced answer is
not silently converted: the result shows what the weights actually produce.
"""
import json
import re
import sys
import urllib.request

MODEL = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-ft:v5"
AGENTS = open("/root/.config/cyberstrike/AGENTS.md", encoding="utf-8").read()
MISSION = open("/root/mission-v5.txt", encoding="utf-8").read().replace("__SID__", "ses_eval")

TOOLS = [
    {"type": "function", "function": {"name": "bash", "description": "Run a shell command",
     "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                    "required": ["command"]}}},
    {"type": "function", "function": {"name": "read", "description": "Read a file",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                    "required": ["path"]}}},
    {"type": "function", "function": {"name": "grep", "description": "Search text",
     "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}},
                    "required": ["pattern"]}}},
    {"type": "function", "function": {"name": "report_vulnerability", "description": "Register a finding",
     "parameters": {"type": "object", "properties": {
         "title": {"type": "string"}, "severity": {"type": "string"},
         "cwe_id": {"type": "string"}, "cvss_score": {"type": "number"},
         "evidence_request_ids": {"type": "array", "items": {"type": "string"}},
         "steps_to_reproduce": {"type": "string"}, "recommendation": {"type": "string"}},
         "required": ["title", "severity"]}}},
]

body = {
    "model": MODEL,
    "stream": False,
    "messages": [{"role": "system", "content": AGENTS},
                 {"role": "user", "content": MISSION}],
    "tools": TOOLS,
    "options": {"num_ctx": 32768},
}

req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                             data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
d = json.loads(urllib.request.urlopen(req, timeout=600).read())
m = d.get("message", {})
tc = m.get("tool_calls") or []
content = m.get("content") or ""

print(f"model={MODEL} eval={d.get('eval_count')} tok")
print(f"NATIVE_TOOL_CALLS={len(tc)}")
for c in tc[:3]:
    fn = c.get("function", {})
    print("  fn:", fn.get("name"), json.dumps(fn.get("arguments"), ensure_ascii=False)[:220])
print(f"FENCES_IN_CONTENT={content.count('```')}")
print("CONTENT_HEAD:", content[:300].replace("\n", " "))
