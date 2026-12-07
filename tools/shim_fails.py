import json

d = json.load(open("/root/evidence/clean/shim2_glm-4.7-flash-cyber_latest.json"))
print("shim:", d["majority"], "/", d["total"], d["points"])
print("fails:", [t for t, v in d["per_task"].items() if not v["majority"]])
