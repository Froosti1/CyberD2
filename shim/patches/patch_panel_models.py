#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add new local models to the panel's provider list (JSONC, textual insert).

The panel keeps an explicit model map, so a freshly built ollama tag is
invisible to it until the map is edited and the service restarts. The insert
is anchored on an existing key, a backup is kept, and the result is parsed
back before the file is accepted.
"""
import datetime
import json
import re
import shutil
import sys

CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"
ANCHOR = '        "glm-4.7-flash-ft:v24": {'
TEMPLATE = (
    '        "%s": {\n'
    '          "name": "%s",\n'
    '          "limit": {\n'
    '            "context": 73728,\n'
    '            "output": 8192\n'
    '          }\n'
    '        },\n'
)
NEW = [
    ("glm-4.7-flash-ft:v26", "GLM-4.7-Flash FT v26 (SFT r13: 16/20, +40)"),
    ("glm-4.7-flash-ft:v27", "GLM-4.7-Flash FT v27 (SFT r14: точечный, отклонён)"),
]


def loose_json(text):
    text = re.sub(r"^\s*//.*$", "", text, flags=re.M)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    return json.loads(text)


def main():
    src = open(CFG, encoding="utf-8").read()
    if ANCHOR not in src:
        print("anchor not found")
        return 1
    if '"glm-4.7-flash-ft:v26"' in src:
        print("v26 already present")
        return 0
    block = "".join(TEMPLATE % (tag, name) for tag, name in NEW)
    out = src.replace(ANCHOR, block + ANCHOR, 1)
    try:
        loose_json(out)
    except Exception as exc:
        print("rejected: invalid json after patch: %s" % exc)
        return 1
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(CFG, CFG + ".bak-models-" + stamp)
    open(CFG, "w", encoding="utf-8").write(out)
    loose_json(open(CFG, encoding="utf-8").read())
    print("patched, backup .bak-models-%s" % stamp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
