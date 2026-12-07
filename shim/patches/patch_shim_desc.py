#!/usr/bin/env python3
"""Always supply `description` when synthesising a bash tool call.

Evidence (20.11, session ses_e05841b8…): the panel executed `/root/accept_check.sh`
with an empty description, returned status=error and an EMPTY output, so no
evidence ids existed and the model then invented `req_ZZZZ`.

Root cause in the shim: synth_tool_call filled `description` only when it appeared
in the schema's `required` list. In the panel's bash schema it is optional, so the
synthesised call had no description — and the panel requires it at execution time.

Fix: if the property exists in the schema, always provide a value.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

OLD = '''    if "command" not in args:
        if "command" in props or not required:
            args["command"] = cmd
        else:
            return None
    return {"index": 0, "id": "call_shim_fence", "type": "function",'''

NEW = '''    if "command" not in args:
        if "command" in props or not required:
            args["command"] = cmd
        else:
            return None
    # `description` is optional in the panel schema but mandatory at execution:
    # without it the panel answers status=error with an empty output.
    if "description" in props and not args.get("description"):
        args["description"] = (cmd.strip().splitlines() or ["шаг миссии"])[0][:120]
    return {"index": 0, "id": "call_shim_fence", "type": "function",'''


def main():
    src = open(P, encoding="utf-8").read()
    if "mandatory at execution" in src:
        print("already patched")
        return
    if OLD not in src:
        raise SystemExit("anchor missing")
    src = src.replace(OLD, NEW, 1)
    shutil.copy2(P, f"{P}.bak-desc-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile

    py_compile.compile(P, doraise=True)
    print("patched ok")


if __name__ == "__main__":
    main()
