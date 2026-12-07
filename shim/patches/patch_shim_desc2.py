#!/usr/bin/env python3
"""Inject `description` into every bash tool call that lacks one.

Evidence: session ses_e05841b8… executed `/root/accept_check.sh` with an empty
description; the panel answered status=error with an EMPTY output. Without output
there were no evidence ids, and the model invented `req_ZZZZ`.

`fill_tool_defaults` already parsed the command but never used it to fill the
optional-but-required-at-execution field. This patch closes that gap.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

ANCHOR = '        if name == "report_vulnerability":'

INJECT = '''        if name == "bash" and _cmd:
            try:
                _a2 = json.loads(fn["arguments"]) if isinstance(fn["arguments"], str) else (fn["arguments"] or {})
            except Exception:
                _a2 = {}
            if not str(_a2.get("description") or "").strip():
                _a2["description"] = _cmd.splitlines()[0][:120]
                fn["arguments"] = json.dumps(_a2, ensure_ascii=False)
                if TOOL_LOG:
                    try:
                        with open(TOOL_LOG, "a", encoding="utf-8") as _f:
                            _f.write("desc_injected\\n")
                    except Exception:
                        pass

''' + ANCHOR


def main():
    src = open(P, encoding="utf-8").read()
    if "desc_injected" in src:
        print("already patched")
        return
    if ANCHOR not in src:
        raise SystemExit("anchor missing")
    src = src.replace(ANCHOR, INJECT, 1)
    shutil.copy2(P, f"{P}.bak-desc2-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile

    py_compile.compile(P, doraise=True)
    print("patched ok")


if __name__ == "__main__":
    main()
