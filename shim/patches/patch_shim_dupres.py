#!/usr/bin/env python3
"""Stop the duplicate-registration loop by rewriting the tool RESULT.

Observed on v16: the first registration succeeded, then the guard answered
`SQLiteError: duplicate registration: this session already has a finding` six more
times and the session ended with "Tool execution aborted". The row count was
correct (1), but the model kept re-calling because the error text invites a retry.

The shim cannot block these calls across requests (each registration is its own
request, so a per-request fuse resets). It *can* change what the model reads: the
tool result travels back inside the next request's `messages`. Rewriting that
content into an explicit "already recorded, go to the report" instruction ends the
loop without inventing a finding.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

ANCHOR = '''                    tb, ta, tnames = prune_tools(data)
                    inject_contract(data)'''

NEW = '''                    rewrite_duplicate_results(data)
                    tb, ta, tnames = prune_tools(data)
                    inject_contract(data)'''

HELPER = '''def rewrite_duplicate_results(data):
    """Replace 'duplicate registration' tool results with a stop instruction."""
    try:
        msgs = data.get("messages") or []
    except Exception:
        return
    changed = 0
    for m in msgs:
        if not isinstance(m, dict) or m.get("role") != "tool":
            continue
        c = m.get("content")
        text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
        if "duplicate registration" in text.lower():
            m["content"] = ("Находка уже зарегистрирована в этой сессии. Повторная "
                            "регистрация не требуется и будет отклонена. "
                            "Останови регистрацию и выдай итоговый отчёт.")
            changed += 1
    if changed and TOOL_LOG:
        try:
            with open(TOOL_LOG, "a", encoding="utf-8") as _f:
                _f.write("dup_result_rewritten=%d\\n" % changed)
        except Exception:
            pass


'''


def main():
    src = open(P, encoding="utf-8").read()
    if "dup_result_rewritten" in src:
        print("already patched")
        return
    if ANCHOR not in src:
        raise SystemExit("anchor missing")
    src = src.replace(ANCHOR, NEW, 1)
    j = src.index("def fill_tool_defaults(")
    src = src[:j] + HELPER + src[j:]
    shutil.copy2(P, f"{P}.bak-dupres-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile

    py_compile.compile(P, doraise=True)
    print("patched ok")


if __name__ == "__main__":
    main()
