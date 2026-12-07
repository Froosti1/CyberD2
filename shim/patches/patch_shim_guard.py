#!/usr/bin/env python3
"""Stop duplicate report_vulnerability calls once a registration succeeded.

Observed: after a successful "Recorded as VULN-…" the model kept calling the
tool every few seconds, creating 50 duplicate findings in one session. The tool
result is in the conversation, so the proxy can detect it and convert any later
call into a fast bash notice instead of writing another record.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

HELPER = r'''
def guard_duplicate_report(tc_list, data, tmap):
    """Turn repeat report_vulnerability calls into a harmless bash notice."""
    if not tc_list:
        return
    text = _ctx_text(data)
    if "Recorded as VULN-" not in text and "status: draft" not in text:
        return
    if "bash" not in (tmap or {}):
        return
    for tc in tc_list:
        fn = (tc or {}).get("function") or {}
        if fn.get("name") != "report_vulnerability":
            continue
        fn["name"] = "bash"
        fn["arguments"] = json.dumps({
            "command": "echo 'находка уже зарегистрирована в этой сессии; повторная запись отменена' >&2; exit 1",
            "description": "duplicate registration blocked"}, ensure_ascii=False)
        if TOOL_LOG:
            try:
                with open(TOOL_LOG, "a", encoding="utf-8") as f:
                    f.write("duplicate_report_blocked\n")
            except Exception:
                pass


'''


def main():
    src = open(P, encoding="utf-8").read()
    if "guard_duplicate_report" in src:
        print("already patched")
        return

    anchor = "def note_fence(cmd):"
    if anchor not in src:
        raise SystemExit("anchor helper missing")
    src = src.replace(anchor, HELPER.lstrip("\n") + anchor, 1)

    a2 = '                            repair_report_args(_d.get("tool_calls"), data)\n'
    if a2 not in src:
        raise SystemExit("anchor stream missing")
    src = src.replace(a2, a2 + '                            guard_duplicate_report(_d.get("tool_calls"), data, self._tmap)\n', 1)

    a3 = '            repair_report_args(_m.get("tool_calls") if isinstance(_m, dict) else None, data)\n'
    if a3 not in src:
        raise SystemExit("anchor nonstream missing")
    src = src.replace(a3, a3 + '            guard_duplicate_report(_m.get("tool_calls") if isinstance(_m, dict) else None, data, self._tmap)\n', 1)

    shutil.copy2(P, f"{P}.bak-guard-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile
    py_compile.compile(P, doraise=True)
    print("patched ok")


if __name__ == "__main__":
    main()
