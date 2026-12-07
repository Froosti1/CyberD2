#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add an evidence-ready nudge to the shim.

Observed failure: a model runs /root/accept_check.sh and evidence_ingest.py,
gets request ids, then keeps re-checking the marker on the baseline URL and
never calls report_vulnerability. The nudge states the next step explicitly
once per conversation, and stops once a registration call exists.
"""
import datetime
import shutil
import sys

SHIM = "/opt/llm-shim/llm_shim.py"
MARK = "[[EVIDENCE-READY]]"

HELPER = '''
EVIDENCE_MARK = "[[EVIDENCE-READY]]"
EVIDENCE_HINT = ("\\n" + EVIDENCE_MARK + "\\n"
                 "Улики уже собраны: в выводе evidence_ingest.py есть ids (req_...). "
                 "Повторно маркер не проверяй и baseline не повторяй. Следующий шаг — "
                 "report_vulnerability с этими id: title, description, severity, cwe_id, "
                 "cvss_score, poc и steps_to_reproduce. Если отчёт уже отправлен, "
                 "заверши миссию коротким итогом.")


def _maybe_evidence_hint(data, msgs):
    """Tell the model to register once the evidence ids exist."""
    if not data.get("tools"):
        return
    blob = ""
    for m in msgs[-10:]:
        if isinstance(m, dict) and m.get("role") == "tool":
            blob += str(m.get("content") or "")[:4000]
    if "req_" not in blob and "ids" not in blob:
        return
    for m in msgs:
        text = str(m.get("content") or "") if isinstance(m, dict) else ""
        if EVIDENCE_MARK in text:
            return
        if isinstance(m, dict) and m.get("role") == "assistant":
            if "report_vulnerability" in json.dumps(m.get("tool_calls") or [],
                                                    ensure_ascii=False):
                return
    msgs.append({"role": "system", "content": EVIDENCE_HINT})


'''

CALL_OLD = '''    msgs = data.get("messages")
    if not isinstance(msgs, list):
        return
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":'''

CALL_NEW = '''    msgs = data.get("messages")
    if not isinstance(msgs, list):
        return
    _maybe_evidence_hint(data, msgs)
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":'''

ANCHOR = "def inject_contract(data):"


def main():
    src = open(SHIM, encoding="utf-8").read()
    if MARK in src:
        print("already patched")
        return 0
    if ANCHOR not in src or CALL_OLD not in src:
        print("anchor not found")
        return 1
    out = src.replace(ANCHOR, HELPER.lstrip("\n") + ANCHOR, 1)
    out = out.replace(CALL_OLD, CALL_NEW, 1)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SHIM, SHIM + ".bak-evidence-" + stamp)
    open(SHIM, "w", encoding="utf-8").write(out)
    print("patched, backup .bak-evidence-%s" % stamp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
