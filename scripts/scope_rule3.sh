#!/bin/bash
# Contract rule 3: repeat-limit applies to lab missions only; the operator's
# interactive re-runs are normal work.
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261201-rule3"

python3 - "$F" <<'PYEOF'
import sys
path = sys.argv[1]
src = open(path, encoding="utf-8").read()
old = "3. Одну и ту же команду не повторяй больше двух раз. После второго повтора смени признак или шаг."
new = ("3. В лабораторных миссиях (заданиях) одну и ту же команду не повторяй больше двух раз: "
       "после второго повтора смени признак или шаг. В обычной работе по запросу оператора "
       "повтор команды допустим, когда оператор просит повторить или когда нужен свежий замер.")
assert old in src, "rule3 not found"
open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
print("rule 3 mission-scoped")
PYEOF

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
