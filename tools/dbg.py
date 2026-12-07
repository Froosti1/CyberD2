import json, bench_brain as bb, bench_rescore as br
tasks = {t[1]: t for t in bb.TASKS}
key = "glm-4.7-flash-ft:v4b"
d = json.load(open("/root/evidence/brain2/brain_%s.json" % key.replace(":", "_"), encoding="utf-8"))
for r in d["rows"]:
    content = r.get("content") or ""
    calls = [{"name": n, "args": a} for n, a in zip(r.get("tools") or [], r.get("call_args") or [])]
    text = bb.norm(content)
    for c in calls:
        text += " " + bb.norm(c["name"] + " " + str(c["args"]))
    f2 = br.check(text, calls, br.SOFT.get(r["id"], tasks[r["id"]][4]))
    if r["pass"] and f2:
        print(r["id"], "PASS->FAIL", f2, "|", content[:200].replace("\n", " "))
