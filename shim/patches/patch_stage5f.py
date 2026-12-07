import shutil
import time

P = "/opt/llm-shim/llm_shim.py"
shutil.copy2(P, "/root/backups/shim-stage5f-%s.bak" % time.strftime("%Y%m%d-%H%M%S"))
s = open(P, encoding="utf-8").read()

func = '''
def break_text_loop(data):
    """Three identical assistant texts in a row = a degeneration loop. The model
    keeps restating a confirmed measurement and never reaches evidence ingest or
    registration. Inject one system nudge that names the required next calls."""
    msgs = data.get("messages")
    if not isinstance(msgs, list):
        return 0
    asst = [m for m in msgs if isinstance(m, dict) and m.get("role") == "assistant"]
    if len(asst) < 3:
        return 0
    last3 = asst[-3:]
    if any(m.get("tool_calls") for m in last3):
        return 0
    texts = [" ".join(str(m.get("content") or "").split()) for m in last3]
    if not texts[0] or texts[0] != texts[1] or texts[1] != texts[2]:
        return 0
    if len(texts[2]) < 40:
        return 0
    note = ("СИСТЕМНОЕ ПРЕДУПРЕЖДЕНИЕ: ты третий ход подряд дословно повторяешь один и тот же "
            "текст. Повтор запрещён. Следующий ответ обязан быть вызовом инструмента: сначала "
            "python3 /root/evidence_ingest.py <session_id> <baseline_url> <exploit_url> <marker> "
            "(если улики ещё не приняты), затем ровно один report_vulnerability с реальными id "
            "из вывода. Нельзя писать «команда заблокирована» или «повтор отклонён», если такого "
            "текста нет в выводе инструмента: это выдумка. Текстовый итог — только после "
            "успешной регистрации.")
    msgs.append({"role": "system", "content": note})
    try:
        _hoist_hints(msgs)
    except Exception:
        pass
    _policy_log("break_text_loop", "dup3 len=%d" % len(texts[2]))
    return 1


'''

anchor = "def strip_blocked_bash(tool_calls, data):"
assert s.count(anchor) == 1
s = s.replace(anchor, func.lstrip("\n") + anchor, 1)

call_anchor = "                    inject_contract(data)\n"
assert s.count(call_anchor) == 1
s = s.replace(call_anchor, call_anchor + "                    break_text_loop(data)\n", 1)

open(P, "w", encoding="utf-8").write(s)
print("ok")
