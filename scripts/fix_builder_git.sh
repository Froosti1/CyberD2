#!/bin/bash
# Make build_snapshot.sh keep the repository history across rebuilds.
set -eu
python3 - <<'PY'
path = "/root/build_snapshot.sh"
src = open(path, encoding="utf-8").read()

old = '''rm -rf "$OUT"
mkdir -p "$OUT"/{INVENTORY,etc,opt,root,engagements,tools}'''
new = '''# keep the git history of previous snapshots across rebuilds
GITBK=""
if [ -d "$OUT/.git" ]; then
  GITBK=$(mktemp -d)
  mv "$OUT/.git" "$GITBK/.git"
fi
rm -rf "$OUT"
mkdir -p "$OUT"/{INVENTORY,etc,opt,root,engagements,tools}
[ -n "$GITBK" ] && mv "$GITBK/.git" "$OUT/.git" && rmdir "$GITBK"'''

if old not in src:
    raise SystemExit("anchor not found")
src = src.replace(old, new, 1)
open(path, "w", encoding="utf-8").write(src)
print("patched", path)
PY
bash -n /root/build_snapshot.sh && echo SYNTAX_OK
# regenerate the shipped copy and the manifest
bash /root/add_tools_docs.sh 2>&1 | tail -4
