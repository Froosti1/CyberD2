#!/usr/bin/env python3
"""Repeat guard: the same bash command more than twice per request is blocked.

Evidence: v13 called browser_proof.py 14 times with the identical baseline URL
(no payload) and got `verdict=not_found` every time. The DPO set taught "don't
repeat after an error", but the model still repeats after a *negative but valid*
result. Data alone will not fix this quickly, so the shim enforces it: the third
identical command in the same request is converted into a bash error that names
the problem and tells the model to change the URL, argument or tool.

Per-request scope is deliberate: a fresh user turn may legitimately re-run the
same check.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

ANCHOR = (
    "        self._tmap = {}\n"
    "        _FUSE_STATE.used = False\n"
    '        body = self.rfile.read(length) if length else b""'
)
REPLACEMENT = (
    "        self._tmap = {}\n"
    "        _FUSE_STATE.used = False\n"
    "        _REPEAT_STATE.seen.clear()\n"
    '        body = self.rfile.read(length) if length else b""'
)

HELPER = (
    "import types as _types\n"
    "_FUSE_STATE = _types.SimpleNamespace(used=False)\n"
    "_REPEAT_STATE = _types.SimpleNamespace(seen={})\n"
    "REPEAT_LIMIT = 2\n"
    "\n"
    "\n"
)

GUARD = (
    '        if name == "bash":\n'
    "            try:\n"
    '                _a = json.loads(args) if isinstance(args, str) else (args or {})\n'
    '                _cmd = (_a.get("command") or "").strip()\n'
    "            except Exception:\n"
    '                _cmd = ""\n'
    "            if _cmd:\n"
    "                _n = _REPEAT_STATE.seen.get(_cmd, 0) + 1\n"
    "                _REPEAT_STATE.seen[_cmd] = _n\n"
    "                if _n > REPEAT_LIMIT:\n"
    '                    fn["arguments"] = json.dumps(\n'
    "                        {\"command\": \"echo 'эта команда уже выполнена \"\n"
    "                                    + str(_n) + \" раз с тем же результатом; \"\n"
    "                                    \"измени URL/аргумент или инструмент, либо переходи к выводу' >&2; exit 1\",\n"
    '                         "description": "repeat guard: команда повторяется"}, ensure_ascii=False)\n'
    "                    if TOOL_LOG:\n"
    "                        try:\n"
    '                            with open(TOOL_LOG, "a", encoding="utf-8") as _f:\n'
    '                                _f.write("repeat_blocked n=%d\\n" % _n)\n'
    "                        except Exception:\n"
    "                            pass\n"
    "                    continue\n"
    "\n"
)


def main():
    src = open(P, encoding="utf-8").read()
    if "repeat_blocked" in src:
        print("already patched")
        return
    if ANCHOR not in src:
        raise SystemExit("anchor missing")

    src = src.replace(ANCHOR, REPLACEMENT, 1)

    marker = "fuse_report_blocked"
    if marker not in src:
        raise SystemExit("fuse marker missing")
    i = src.index(marker)
    # insert the guard right before the report_vulnerability fuse block
    line_start = src.rfind("\n", 0, i) + 1
    # walk back to the start of the enclosing `if name == "report_vulnerability":`
    cut = src.rfind('        if name == "report_vulnerability":', 0, line_start)
    if cut == -1:
        raise SystemExit("fuse block start not found")
    src = src[:cut] + GUARD + src[cut:]

    # helper must precede fill_tool_defaults
    j = src.index("def fill_tool_defaults(")
    if "_REPEAT_STATE" not in src[:j]:
        src = src[:j] + HELPER + src[j:]

    shutil.copy2(P, f"{P}.bak-repeat-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile

    py_compile.compile(P, doraise=True)
    print("patched ok, refs:", src.count("_REPEAT_STATE"))


if __name__ == "__main__":
    main()
