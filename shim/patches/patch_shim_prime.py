#!/usr/bin/env python3
"""Prime the report fuse from the transcript, so a recorded finding blocks retries.

Why: the per-request fuse resets on every request, and each registration attempt is
its own request. The transcript, however, travels with every request and contains
either `Recorded as VULN-…` or `duplicate registration`. If either is present, a
second registration in this session is by definition redundant.

Effect: any `report_vulnerability` call in a request whose history already shows a
recorded finding is converted to a fast bash error that tells the model to write the
report. Row count stays 1 and the session stops instead of aborting.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

HELPER = '''def prime_fuse_from_transcript(data):
    """Set the fuse when the conversation already contains a recorded finding."""
    try:
        msgs = data.get("messages") or []
    except Exception:
        return
    for m in msgs:
        if not isinstance(m, dict):
            continue
        c = m.get("content")
        text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
        low = text.lower()
        if "recorded as vuln-" in low or "duplicate registration" in low:
            _FUSE_STATE.used = True
            if TOOL_LOG:
                try:
                    with open(TOOL_LOG, "a", encoding="utf-8") as _f:
                        _f.write("fuse_primed_from_transcript\\n")
                except Exception:
                    pass
            return


'''

ANCHOR = "                    rewrite_duplicate_results(data)"


def main():
    src = open(P, encoding="utf-8").read()
    if "fuse_primed_from_transcript" in src:
        print("already patched")
        return
    if ANCHOR not in src:
        raise SystemExit("anchor missing")
    src = src.replace(ANCHOR, "                    prime_fuse_from_transcript(data)\n" + ANCHOR, 1)
    j = src.index("def fill_tool_defaults(")
    src = src[:j] + HELPER + src[j:]
    shutil.copy2(P, f"{P}.bak-prime-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile

    py_compile.compile(P, doraise=True)
    print("patched ok")


if __name__ == "__main__":
    main()
