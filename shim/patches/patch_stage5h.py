import shutil
import time

P = "/opt/llm-shim/llm_shim.py"
shutil.copy2(P, "/root/backups/shim-stage5h-%s.bak" % time.strftime("%Y%m%d-%H%M%S"))
s = open(P, encoding="utf-8").read()

func = '''
_REQ_ID_RE = re.compile(r"req_[0-9A-Za-z]{6,}")
_REG_NAG = {}


def force_registration(data):
    """Evidence ids exist, no report_vulnerability call yet, and the model just
    answered with text only. Restate the exact registration contract with the real
    ids, at most three times per session."""
    msgs = data.get("messages")
    if not isinstance(msgs, list) or not msgs:
        return 0
    ids = []
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "tool":
            for x in _REQ_ID_RE.findall(str(m.get("content") or "")):
                if x not in ids:
                    ids.append(x)
    if not ids:
        return 0
    reported = False
    for m in msgs:
        if not isinstance(m, dict) or m.get("role") != "assistant":
            continue
        for tc in (m.get("tool_calls") or []):
            if isinstance(tc, dict) and ((tc.get("function") or {}).get("name") == "report_vulnerability"):
                reported = True
    if reported:
        return 0
    last_asst = None
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "assistant":
            last_asst = m
    if not isinstance(last_asst, dict) or last_asst.get("tool_calls"):
        return 0
    if not str(last_asst.get("content") or "").strip():
        return 0
    key = _session_key(msgs)
    if _REG_NAG.get(key, 0) >= 3:
        return 0
    _REG_NAG[key] = _REG_NAG.get(key, 0) + 1
    note = ("СИСТЕМНОЕ ТРЕБОВАНИЕ: улики уже приняты хранилищем, id: " + ", ".join(ids[:4]) +
            ". Регистрации находки ещё нет. Следующий ответ обязан быть ровно одним вызовом "
            "report_vulnerability с полями title, description, severity, cwe_id, cvss_score, poc, "
            "evidence_request_ids (только эти реальные id), steps_to_reproduce. Текстовый итог "
            "без регистрации запрещён.")
    msgs.append({"role": "system", "content": note})
    try:
        _hoist_hints(msgs)
    except Exception:
        pass
    _policy_log("force_registration", "key=%s ids=%d nag=%d" % (key, len(ids), _REG_NAG[key]))
    return 1


'''

anchor = "def break_text_loop(data):"
assert s.count(anchor) == 1
s = s.replace(anchor, func.lstrip("\n") + anchor, 1)

call_anchor = "                    break_text_loop(data)\n"
assert s.count(call_anchor) == 1
s = s.replace(call_anchor, call_anchor + "                    force_registration(data)\n", 1)

open(P, "w", encoding="utf-8").write(s)
print("ok")
