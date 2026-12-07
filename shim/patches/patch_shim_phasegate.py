#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Phase gate: after evidence ids exist, only the registration tool is offered.

The observed loop is: evidence is ingested, ids are in the transcript, and the
model keeps running bash checks instead of registering. Restricting the tool
list to report_vulnerability removes the loop path; the model either files the
finding or ends with text. The gate opens when a registration call appears in
the transcript, and it never fires when no evidence ids are present.
"""
import datetime
import shutil
import sys

SHIM = "/opt/llm-shim/llm_shim.py"
MARK = "[[PHASE-GATE]]"

HELPER = '''
PHASE_GATE_MARK = "[[PHASE-GATE]]"


def force_registration_tool(data):
    """Leave only report_vulnerability once evidence ids are in the transcript."""
    if not data.get("tools"):
        return
    msgs = data.get("messages")
    if not isinstance(msgs, list):
        return
    blob = ""
    for m in msgs[-10:]:
        if isinstance(m, dict) and m.get("role") == "tool":
            blob += str(m.get("content") or "")[:4000]
    if "req_" not in blob and "ids" not in blob:
        return
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "assistant":
            if "report_vulnerability" in json.dumps(m.get("tool_calls") or [],
                                                    ensure_ascii=False):
                return
    keep = [t for t in data["tools"]
            if isinstance(t, dict)
            and ((t.get("function") or {}).get("name") == "report_vulnerability")]
    if keep and len(keep) != len(data["tools"]):
        data["tools"] = keep


'''

CALL_OLD = '''                    inject_contract(data)
                    self._tmap = tool_map(data)'''
CALL_NEW = '''                    inject_contract(data)
                    force_registration_tool(data)
                    self._tmap = tool_map(data)'''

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
    shutil.copy2(SHIM, SHIM + ".bak-phasegate-" + stamp)
    open(SHIM, "w", encoding="utf-8").write(out)
    print("patched, backup .bak-phasegate-%s" % stamp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
