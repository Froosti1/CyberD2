#!/usr/bin/env python3
"""Apply tool-call repairs to Ollama's streaming /api/chat (NDJSON).

Why: the panel talks to the shim on 11435, but for agent runs it uses Ollama's
native streaming endpoint (`application/x-ndjson`), which the shim did not parse —
only SSE and plain JSON were handled. So every repair (description injection, task
block, report fuse, duplicate guard) was silently skipped on exactly the requests
that matter.

Evidence: session ses_e05807038… executed /root/accept_check.sh with an empty
description -> status=error, EMPTY output; `desc_injected` never appeared for it,
while isolated calls to fill_tool_defaults do add the field.

Fix: if the upstream content type is NDJSON (or the path is /api/*), read the whole
body, apply the same repairs per object, and re-emit as NDJSON.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

ANCHOR = '''        data = resp.read()
        try:
            obj = json.loads(data)'''

NEW = '''        # Ollama's native streaming endpoint returns NDJSON, not SSE and not a
        # single JSON document. Without this branch every repair below is skipped
        # for the panel's agent runs.
        if "ndjson" in ctype or self.path.startswith("/api/chat"):
            raw = resp.read()
            out_lines = []
            any_tc = False
            for line in raw.splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                    fix_payload(obj)
                    _m = obj.get("message")
                    if isinstance(_m, dict) and _m.get("tool_calls"):
                        fill_tool_defaults(_m.get("tool_calls"), self._tmap)
                        repair_report_args(_m.get("tool_calls"), line)
                        guard_duplicate_report(_m.get("tool_calls"), line, self._tmap)
                        any_tc = True
                    elif isinstance(_m, dict) and obj.get("done") and not any_tc:
                        _tc = synth_tool_call(_m.get("content") or "", self._tmap)
                        if _tc:
                            _m["tool_calls"] = [_tc]
                            _m["content"] = ""
                    out_lines.append(json.dumps(obj, ensure_ascii=False).encode())
                except Exception:
                    out_lines.append(line)
            data = b"\\n".join(out_lines) + b"\\n"
            if TOOL_LOG:
                try:
                    with open(TOOL_LOG, "a", encoding="utf-8") as _f:
                        _f.write("ndjson_repaired lines=%d tool_calls=%s\\n" % (len(out_lines), any_tc))
                except Exception:
                    pass
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() not in SKIP_RESP_HEADERS:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            conn.close()
            return

''' + ANCHOR


def main():
    src = open(P, encoding="utf-8").read()
    if "ndjson_repaired" in src:
        print("already patched")
        return
    if ANCHOR not in src:
        raise SystemExit("anchor missing")
    src = src.replace(ANCHOR, NEW, 1)
    shutil.copy2(P, f"{P}.bak-ndjson-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile

    py_compile.compile(P, doraise=True)
    print("patched ok")


if __name__ == "__main__":
    main()
