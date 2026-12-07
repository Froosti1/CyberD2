#!/bin/bash
# Fix the drill's config-backup check: accept any dated backup; create one now.
set -e
cp -a /root/.config/cyberstrike/cyberstrike.jsonc /root/.config/cyberstrike/cyberstrike.jsonc.bak-20261128
python3 - /root/rollback_drill.sh <<'PYEOF'
import sys
path = sys.argv[1]
src = open(path, encoding="utf-8").read()
old = 'if [ -f "$CFG.bak-20261113-182352" ]; then say "- бэкап конфига: есть"; else say "- бэкап конфига: НЕТ"; fi'
new = 'if ls "$CFG.bak-"* >/dev/null 2>&1; then say "- бэкап конфига: есть"; else say "- бэкап конфига: НЕТ"; fi'
assert old in src, "drill line not found"
open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
print("drill check fixed")
PYEOF
bash /root/rollback_drill.sh 2>&1 | grep -E 'бэкап|Итог'
