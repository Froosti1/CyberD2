import json

d = json.load(open("/root/evidence/clean/shim2_cyber.json"))
print("majority:", d["majority"], "points:", d["points"], "minutes:", d["minutes"])
print("fails:", [t for t, v in d["per_task"].items() if not v["majority"]])
