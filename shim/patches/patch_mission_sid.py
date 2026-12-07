#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make mission_run.sh substitute __SID__ itself, so no harness can forget it.

Observed failure: the XSS lab mission on tag :sg scored -20 with
`evidence_request_ids: []`. The transcript shows why - the model called

    python3 /root/evidence_ingest.py ses_20251121_wXBzT_6e6hO '...' '...' alert

while the real session was different. That id does not exist anywhere in the
system: it is the model's invention, because the prompt text still contained the
literal placeholder `__SID__`.

Root cause is in my harness, not in the prompt and not in the model:
`run_one.sh` does `sed "s/__SID__/$SID/g"` before sending, but
`mission_run.sh` - used by every other harness - read the file verbatim. Any
prompt carrying the placeholder therefore reached the model as-is.

Fix at the lowest level: mission_run.sh performs the substitution when it builds
the request body, so every caller is covered. The placeholder is replaced in the
JSON payload only; the prompt file on disk is left untouched.
"""
import datetime
import py_compile
import shutil
import subprocess
import sys

PATH = "/root/mission_run.sh"
OLD_PY = '''python3 - "$PF" "$MODEL" "$PROV" > /tmp/body.json <<'PY'
import json, sys
json.dump({"model": {"providerID": sys.argv[3], "modelID": sys.argv[2]},
           "agent": "cyberstrike",
           "parts": [{"type": "text", "text": open(sys.argv[1]).read()}]}, sys.stdout)
PY'''

NEW_PY = '''python3 - "$PF" "$MODEL" "$PROV" "$SID" > /tmp/body.json <<'PY'
import json, sys
# Every caller is covered here: a prompt may carry __SID__ as a placeholder, and
# a model that receives it literally invents a plausible id instead (observed:
# ses_20251121_wXBzT_6e6hO), which silently breaks evidence collection.
text = open(sys.argv[1]).read()
if "__SID__" in text:
    text = text.replace("__SID__", sys.argv[4])
json.dump({"model": {"providerID": sys.argv[3], "modelID": sys.argv[2]},
           "agent": "cyberstrike",
           "parts": [{"type": "text", "text": text}]}, sys.stdout)
print("placeholder_substituted=%s" % ("__SID__" not in text), file=sys.stderr)
PY'''


def main():
    apply = "--apply" in sys.argv
    src = open(PATH, encoding="utf-8").read()
    if "__SID__\") in text" in src or 'text.replace("__SID__"' in src:
        print("уже патчено")
        return 0
    if OLD_PY not in src:
        print("не найден исходный блок построения тела запроса")
        return 1
    out = src.replace(OLD_PY, NEW_PY, 1)
    if apply:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(PATH, PATH + ".bak-sid-" + stamp)
        open(PATH, "w", encoding="utf-8").write(out)
        rc = subprocess.run(["bash", "-n", PATH]).returncode
        print("применено, бэкап .bak-sid-%s, bash -n rc=%d" % (stamp, rc))
        return rc
    print("DRY RUN OK: правка применима")
    return 0


if __name__ == "__main__":
    sys.exit(main())
