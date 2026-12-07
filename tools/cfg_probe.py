import json, re
p = "/root/.config/cyberstrike/cyberstrike.jsonc"
raw = open(p).read()
s = re.sub(r"^\s*//.*$", "", raw, flags=re.M)
try:
    d = json.loads(s)
except Exception as exc:
    print("parse_error", exc); print(raw[:800]); raise SystemExit
prov = d.get("provider") or {}
for k, v in prov.items():
    if isinstance(v, dict):
        print("PROVIDER", k, "| keys:", list(v.keys())[:8])
        print("   ", json.dumps(v, ensure_ascii=False)[:500])
print("---DEFAULTS---")
print(json.dumps({k: d.get(k) for k in ("model", "small_model", "agent") if k in d}, ensure_ascii=False)[:400])
