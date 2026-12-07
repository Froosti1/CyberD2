#!/usr/bin/env python3
import json

d = json.load(open("/tmp/agents.json"))
a = [x for x in d if x["name"] == "cyberstrike"][0]
p = a.get("permission")
print("type:", type(p).__name__, "len:", len(p) if hasattr(p, "__len__") else "?")
if isinstance(p, list):
    print("sample:", json.dumps(p[:3], ensure_ascii=False)[:600])
    hits = [x for x in p if "report_vulnerability" in json.dumps(x) or "vulnerab" in json.dumps(x)]
    print("hits:", len(hits))
    for h in hits[:5]:
        print(json.dumps(h, ensure_ascii=False)[:400])
elif isinstance(p, dict):
    for k, v in p.items():
        if "report" in k or "vuln" in k:
            print(k, v)
