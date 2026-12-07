#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shim guard: never forward an empty assistant turn.

Measured defect (21.11): v16 sometimes finishes with `done=stop`, 0 characters
of `content` and 300+ characters of `thinking` — the model answered inside the
reasoning channel and the panel received nothing. In a mission that is a lost
step; in the benchmark it is a guaranteed -10.

Fix: when the upstream turn is finished, has no tool calls and no visible text,
but does have reasoning, the last part of the reasoning becomes the visible
answer, and the event is logged as RECOVER_THINKING so the frequency stays
measurable. Nothing is invented: only text the model itself produced is used.
"""
import re
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"

HELPER = '''

def recover_from_thinking(text):
    """Visible answer for a turn that was spent entirely inside reasoning."""
    t = (text or "").strip()
    if not t:
        return ""
    parts = [p.strip() for p in re.split(r"\\n\\s*\\n", t) if p.strip()]
    body = parts[-1] if parts else t
    if len(body) > 1500:
        body = body[-1500:]
    return body


def log_recover(n):
    try:
        with open(TOOL_LOG, "a", encoding="utf-8") as f:
            f.write("RECOVER_THINKING len=%d ts=%d\\n" % (n, int(time.time())))
    except Exception:
        pass

'''

NDJSON_OLD = '''                    elif isinstance(_m, dict) and obj.get("done") and not any_tc:
                        _tc = synth_tool_call(_m.get("content") or "", self._tmap)
                        if _tc:
                            _m["tool_calls"] = [_tc]
                            _m["content"] = ""
'''

NDJSON_NEW = '''                    elif isinstance(_m, dict) and obj.get("done") and not any_tc:
                        _tc = synth_tool_call(_m.get("content") or "", self._tmap)
                        if _tc:
                            _m["tool_calls"] = [_tc]
                            _m["content"] = ""
                        elif not (_m.get("content") or "").strip():
                            _th = (_m.get("thinking") or "").strip()
                            if _th:
                                _m["content"] = recover_from_thinking(_th)
                                log_recover(len(_m["content"]))
'''

PLAIN_OLD = '''            if isinstance(_m, dict) and not _m.get("tool_calls"):
                _tc = synth_tool_call(_m.get("content") or "", self._tmap)
                if _tc:
                    _m["tool_calls"] = [_tc]
                    obj["choices"] = obj.get("choices") or []
'''

PLAIN_NEW = '''            if isinstance(_m, dict) and not _m.get("tool_calls"):
                _tc = synth_tool_call(_m.get("content") or "", self._tmap)
                if _tc:
                    _m["tool_calls"] = [_tc]
                    obj["choices"] = obj.get("choices") or []
                elif not (_m.get("content") or "").strip():
                    _th = (_m.get("thinking") or "").strip()
                    if _th:
                        _m["content"] = recover_from_thinking(_th)
                        log_recover(len(_m["content"]))
'''


def main():
    src = open(PATH, encoding="utf-8").read()
    if "def recover_from_thinking" in src:
        print("already patched")
        return 0

    n_nd = src.count(NDJSON_OLD)
    n_pl = src.count(PLAIN_OLD)
    anchor = "\n\n_TL = threading.local()\n"
    if anchor not in src or n_nd != 1 or n_pl != 1:
        print("anchor=%s ndjson=%d plain=%d — отказ, правка не применена"
              % (anchor in src, n_nd, n_pl))
        return 2

    bak = PATH + ".bak-recover-" + time.strftime("%H%M%S")
    shutil.copy2(PATH, bak)

    out = src.replace(anchor, HELPER + anchor, 1)
    out = out.replace(NDJSON_OLD, NDJSON_NEW, 1)
    out = out.replace(PLAIN_OLD, PLAIN_NEW, 1)

    compile(out, PATH, "exec")          # syntax check before writing
    open(PATH, "w", encoding="utf-8").write(out)
    print("patched, backup=%s" % bak)
    return 0


if __name__ == "__main__":
    sys.exit(main())
