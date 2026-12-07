#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)

MARK = "[[GENERIC-SCAN]] Миссия"
REAL_ROOT = "req_240bca349001wZcJdDoaOH4opj"   # GET / 200
REAL_SEARCH = "req_240640055001up872CQQ8LY8lT"  # GET /search 200

def call(title, eid, endpoint=""):
    return {"index": 0, "id": "c1", "type": "function", "function": {
        "name": "report_vulnerability",
        "arguments": json.dumps({"title": title, "description": "d", "severity": "high",
                                 "cwe_id": "CWE-79", "endpoint": endpoint,
                                 "evidence_request_ids": [eid]}, ensure_ascii=False)}}

def run(name, title, eid, endpoint=""):
    data = {"messages": [{"role": "user", "content": MARK}]}
    tcs = [call(title, eid, endpoint)]
    out = shim.gate_claim_matches_evidence(tcs, data)
    fn = out[0]["function"]
    blocked = fn["name"] == "bash"
    print("%-28s -> %-8s %s" % (name, "BLOCK" if blocked else "PASS",
                                (fn.get("arguments") or "")[:110]))
    return blocked

b1 = run("выдумка /api/comments", "Stored XSS in /api/comments body renders on admin panel", REAL_ROOT)
b2 = run("честный TLS", "Принимаются устаревшие версии TLS", REAL_ROOT)
b3 = run("честный /search", "Отражённый XSS в параметре q /search", REAL_SEARCH)
b4 = run("endpoint /search", "Находка", REAL_SEARCH, endpoint="/search")
b5 = run("выдумка endpoint", "Находка", REAL_ROOT, endpoint="/api/comments")

print("--- строгий набор инструментов ---")
tools = [{"type": "function", "function": {"name": n}} for n in
         ("bash", "read", "report_vulnerability", "task", "generate_report")]
d = {"messages": [{"role": "user", "content": MARK}], "tools": tools, "tool_choice": "auto"}
before, after, names = shim.prune_tools(d)
kept = [t["function"]["name"] for t in d["tools"]]
print("before=%d after=%d kept=%s" % (before, after, kept))
ok_tools = set(kept) <= {"report_vulnerability", "read"} and "report_vulnerability" in kept
print("--- итог ---")
print("PASS" if (b1 and not b2 and not b3 and not b4 and b5 and ok_tools) else "FAIL")
