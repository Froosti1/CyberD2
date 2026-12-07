import json

d = json.load(open("/root/evidence/probe12_glm-4.7-flash-cyber_latest.json"))
for c in d["cases"]:
    print("=" * 70)
    print(c["id"], "| class", c["class"])
    for i, a in enumerate(c["answers"]):
        print(f"--- run{i+1} ---")
        print(a[:600])
        print()
