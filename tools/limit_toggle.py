import sys
P = "/opt/llm-shim/llm_shim.py"
s = open(P, encoding="utf-8").read()
old = "DEDUPE_LIMIT = 3"
new = "DEDUPE_LIMIT = 2"
if sys.argv[1] == "2":
    assert s.count(old) == 1, "const not found"
    s = s.replace(old, new)
elif sys.argv[1] == "3":
    assert s.count(new) == 1, "const not found"
    s = s.replace(new, old)
open(P, "w", encoding="utf-8").write(s)
print("DEDUPE_LIMIT ->", sys.argv[1])
