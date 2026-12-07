#!/usr/bin/env python3
"""Fuse: at most one report_vulnerability per model request.

The DB trigger stops duplicate ROWS, but by then the model has already spent 16
turns and the session aborts with "Tool execution aborted". A second line of
defence belongs in the shim: the first report call in a request passes, any later
one becomes a fast bash error saying the finding is already recorded.

Reset point is `_proxy`, which already resets per-request state.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

ANCHOR = (
    "        self._tmap = {}\n"
    '        body = self.rfile.read(length) if length else b""'
)
REPLACEMENT = (
    "        self._tmap = {}\n"
    "        _FUSE_STATE.used = False\n"
    '        body = self.rfile.read(length) if length else b""'
)

HELPER = (
    "import types as _types\n"
    "_FUSE_STATE = _types.SimpleNamespace(used=False)\n"
    "\n"
    "\n"
)

FUSE_CODE = (
    '        if name == "report_vulnerability":\n'
    "            if _FUSE_STATE.used:\n"
    '                fn["name"] = "bash"\n'
    '                fn["arguments"] = json.dumps(\n'
    '                    {"command": "echo \'находка уже зарегистрирована в этой сессии; '
    'повторная запись не выполняется\' >&2; exit 1",\n'
    '                     "description": "fuse: повторная регистрация заблокирована"},\n'
    "                    ensure_ascii=False)\n"
    "                if TOOL_LOG:\n"
    "                    try:\n"
    '                        with open(TOOL_LOG, "a", encoding="utf-8") as _f:\n'
    '                            _f.write("fuse_report_blocked\\n")\n'
    "                    except Exception:\n"
    "                        pass\n"
    "                continue\n"
    "            _FUSE_STATE.used = True\n"
    "\n"
)


def main():
    src = open(P, encoding="utf-8").read()
    if "fuse_report_blocked" in src:
        print("already patched")
        return
    if ANCHOR not in src:
        raise SystemExit("proxy anchor missing")

    src = src.replace(ANCHOR, REPLACEMENT, 1)

    marker = "never advertised in this deployment"
    if marker not in src:
        raise SystemExit("blocklist marker missing")
    i = src.index(marker)
    line_start = src.rfind("\n", 0, i) + 1
    src = src[:line_start] + FUSE_CODE + src[line_start:]

    j = src.index("def fill_tool_defaults(")
    src = src[:j] + HELPER + src[j:]

    shutil.copy2(P, f"{P}.bak-fuse-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile

    py_compile.compile(P, doraise=True)
    print("patched ok, fuse refs:", src.count("_FUSE_STATE"))


if __name__ == "__main__":
    main()
