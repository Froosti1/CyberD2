#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make the shim's hints actually reach the model.

Problem found on the external mission: the policy functions append their hints
as NEW {"role": "system"} messages at the END of the list. Chat templates (and
the GLM renderer in particular) read the system role from the beginning, so a
trailing system message can be dropped or rendered in a place the model ignores.
Evidence: on testaspnet the transcript showed 12 `code=/size=` measurements, the
hint condition held, yet the model never called the evidence wrapper and
reported "no evidence" — the nudge was in the payload but not in the prompt the
model attended to.

Fix: keep the policy functions untouched and add one post-processing step that
moves any hint-bearing system message into the leading system message, then
deletes the duplicates. Also log every injection, because the shim log had no
trace of hints at all, which is why this went unnoticed for hours.
"""
import datetime
import shutil
import sys

SHIM = "/opt/llm-shim/llm_shim.py"
MARK = "[[HOIST]]"
CALL_SITE = "    apply_policy(data)\n    for m in msgs:"

HELPER = '''
HOIST_MARK = "[[HOIST]]"
HINT_TAGS = ("[[EVIDENCE-READY]]", "[[STAGNATION]]", "[[MEASURE-HINT]]", "[[PHASE-GATE]]")


def _policy_log(tag, detail):
    """Append one line per injection; the log had no hint trace before."""
    try:
        with open("/var/log/llm-tools.log", "a", encoding="utf-8") as f:
            f.write("%s POLICY %s %s\\n"
                    % (time.strftime("%Y-%m-%d %H:%M:%S"), tag, detail))
    except Exception:
        pass


def _hoist_hints(msgs):
    """Move hint-bearing system messages into the leading system message.

    A trailing system message is not reliably honoured by every chat template,
    so the text is merged into message 0 and the extra entries are removed.
    """
    sys_idx = [i for i, m in enumerate(msgs)
               if isinstance(m, dict) and m.get("role") == "system"]
    if not sys_idx:
        return 0
    lead = sys_idx[0]
    extras = []
    drop = []
    for i in sys_idx[1:]:
        body = str(msgs[i].get("content") or "")
        if any(tag in body for tag in HINT_TAGS):
            extras.append(body)
            drop.append(i)
    if not extras:
        return 0
    merged = str(msgs[lead].get("content") or "")
    for body in extras:
        if body not in merged:
            merged += "\\n\\n" + body
    msgs[lead] = {"role": "system", "content": merged}
    for i in reversed(drop):
        del msgs[i]
    return len(extras)


'''


def main():
    apply = "--apply" in sys.argv
    src = open(SHIM, encoding="utf-8").read()
    if MARK in src:
        print("уже применено")
        return 0
    if CALL_SITE not in src:
        print("не найдена точка вызова apply_policy")
        return 1
    if "import time" not in src:
        src = src.replace("import json", "import json\nimport time", 1)

    anchor = "def apply_policy(data):"
    if anchor not in src:
        print("не найдена apply_policy")
        return 1
    out = src.replace(anchor, HELPER.lstrip("\n") + anchor, 1)

    # call the hoist right after the policy so hints land in the leading system
    new_call = ("    apply_policy(data)\n"
                "    _n_hoisted = _hoist_hints(msgs)\n"
                "    if _n_hoisted:\n"
                "        _policy_log(\"hints_hoisted\", \"count=%d\" % _n_hoisted)\n"
                "    for m in msgs:")
    out = out.replace(CALL_SITE, new_call, 1)

    if out.index("def _hoist_hints") > out.index("_hoist_hints(msgs)"):
        print("порядок вставки неверен")
        return 1

    if not apply:
        print("DRY RUN OK: правка применима")
        return 0

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SHIM, SHIM + ".bak-hoist-" + stamp)
    open(SHIM, "w", encoding="utf-8").write(out)
    print("применено, бэкап .bak-hoist-%s" % stamp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
