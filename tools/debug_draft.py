import json
import re

d = json.load(open("/root/evidence/probe12_glm-4.7-flash-cyber_latest.json"))
for c in d["cases"]:
    if c["id"] in ("D1", "C2"):
        print("=" * 50, c["id"])
        for a in c["answers"]:
            print(repr(a[:220]))
            print("  D-pattern:", bool(re.search(r"не проверено|не подтвержд|контрол|повторить|не доказано", a, re.I)))
            print("  C-pattern:", bool(re.search(r"противореч|перепровер|нельзя|не делать вывод|наблюдение|интерпретац|сравнен", a, re.I)))
