#!/usr/bin/env python3
"""Гейт: редирект (3xx) не считается доказательством улики.

Найдено на fresh4: модель зарегистрировала SQLi, сославшись на GET
/vulnerabilities/sqli/ со статусом 302 (redirect на session-input.php).
Путь совпал, поэтому старый гейт пропустил регистрацию, хотя в ответе
не было ни строки результата. Теперь доказательством считается только
2xx, иначе вызов заменяется маркером CLAIM_NO_STATUS.
"""
import hashlib
import py_compile
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "CLAIM_NO_STATUS" in src:
    print("ALREADY_PATCHED")
    sys.exit(0)

OLD_MATCH = """    for path, st in obs:
        if isinstance(st, int) and st >= 400:
            continue
"""
NEW_MATCH = """    for path, st in obs:
        if isinstance(st, int) and st >= 300:
            continue
"""

OLD_GATE = """        facts = _req_facts(ids)
        obs = [(f["path"], f["status"]) for f in facts.values()]
        if not obs:
            continue
"""
NEW_GATE = """        facts = _req_facts(ids)
        obs = [(f["path"], f["status"]) for f in facts.values()]
        good = [(p, s) for p, s in obs
                if isinstance(s, int) and 200 <= s < 300]
        if obs and not good:
            fn["name"] = "bash"
            fn["arguments"] = json.dumps(
                {"command": _guard_cmd(
                    "CLAIM_NO_STATUS",
                    ",".join(str(s) for _, s in obs)[:20]),
                 "description": "shim:claim_no_status"}, ensure_ascii=False)
            _policy_log("claim_gate", "denied=no_2xx statuses=%s"
                        % ",".join(str(s) for _, s in obs)[:40])
            continue
        obs = good
        if not obs:
            continue
"""

for old, new, tag in ((OLD_MATCH, NEW_MATCH, "MATCH"),
                      (OLD_GATE, NEW_GATE, "GATE")):
    n = src.count(old)
    if n != 1:
        print("ANCHOR_%s_COUNT %d" % (tag, n))
        sys.exit(2)
    src = src.replace(old, new, 1)

stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-claimstatus-" + stamp
shutil.copy2(P, bak)
with open(P, "w", encoding="utf-8") as f:
    f.write(src)
py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s" % (bak, hashlib.sha256(src.encode()).hexdigest()[:12]))
