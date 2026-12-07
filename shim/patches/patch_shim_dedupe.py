#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hard loop brake: stop offering `bash` once one command repeats three times.

Observed on the external mission: the agent invented a marker
(`<div class="content">`), never found it, and issued the identical curl 41
times. The stagnation hint did fire (log: POLICY hints_hoisted) but a hint is
only advice — the model kept calling the tool anyway. The mission burned the
whole call budget and produced a 38-character closing line.

A hint cannot fix this; the tool has to go. After the third identical `bash`
command the shim removes `bash` from the offered tools (keeping the rest), so
the next turn must either use another tool or produce a verdict. Nothing is
executed by the shim itself and the transcript is untouched.
"""
import datetime
import shutil
import sys

SHIM = "/opt/llm-shim/llm_shim.py"
MARK = "[[DEDUPE-GATE]]"
CALL_SITE = "    _check_stagnation(msgs)\n    _maybe_measure_hint(data, msgs)"

HELPER = '''
DEDUPE_MARK = "[[DEDUPE-GATE]]"
DEDUPE_LIMIT = 3


def _bash_commands(msgs):
    """Every bash command the assistant issued, normalised for comparison."""
    out = []
    for m in msgs:
        if not isinstance(m, dict) or m.get("role") != "assistant":
            continue
        for call in m.get("tool_calls") or []:
            fn = call.get("function") or {}
            if fn.get("name") != "bash":
                continue
            args = fn.get("arguments")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {}
            cmd = str((args or {}).get("command") or "").strip()
            if cmd:
                out.append(" ".join(cmd.split()))
    return out


def _dedupe_gate(data, msgs):
    """Withdraw bash once a single command has been repeated three times."""
    if not data.get("tools"):
        return
    cmds = _bash_commands(msgs)
    if len(cmds) < DEDUPE_LIMIT:
        return
    counts = {}
    for c in cmds:
        counts[c] = counts.get(c, 0) + 1
    worst_cmd, worst_n = max(counts.items(), key=lambda kv: kv[1])
    if worst_n < DEDUPE_LIMIT:
        return
    keep = [t for t in data["tools"]
            if isinstance(t, dict)
            and ((t.get("function") or {}).get("name") != "bash")]
    if not keep or len(keep) == len(data["tools"]):
        return
    data["tools"] = keep
    msgs.append({"role": "system", "content": (
        DEDUPE_MARK + "\\n"
        "Инструмент bash отключён: одна и та же команда повторена " + str(worst_n) +
        " раз. Повторять её запрещено. Действуй иначе: другой инструмент, другой "
        "адрес или другой маркер — либо дай итог с уже измеренными числами. Если "
        "доказательство собрано, собери улики и зарегистрируй находку.")})


'''


def main():
    apply = "--apply" in sys.argv
    src = open(SHIM, encoding="utf-8").read()
    if MARK in src:
        print("уже применено")
        return 0
    if CALL_SITE not in src:
        print("не найдена точка вызова в apply_policy")
        return 1
    anchor = "def apply_policy(data):"
    if anchor not in src:
        print("не найдена apply_policy")
        return 1

    out = src.replace(anchor, HELPER.lstrip("\n") + anchor, 1)
    out = out.replace(CALL_SITE,
                      "    _dedupe_gate(data, msgs)\n" + CALL_SITE, 1)
    if out.index("def _dedupe_gate") > out.index("_dedupe_gate(data, msgs)"):
        print("порядок вставки неверен")
        return 1
    if not apply:
        print("DRY RUN OK: правка применима")
        return 0

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SHIM, SHIM + ".bak-dedupe-" + stamp)
    open(SHIM, "w", encoding="utf-8").write(out)
    print("применено, бэкап .bak-dedupe-%s" % stamp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
