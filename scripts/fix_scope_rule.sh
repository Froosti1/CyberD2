#!/bin/bash
# Fix 1: MISSION-CONTRACT rule 1 — the operator's explicit in-session request
# is authorization (equal to the mission task).
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261201-scope"

python3 - "$F" <<'PYEOF'
import sys
path = sys.argv[1]
src = open(path, encoding="utf-8").read()
old = (
    "1. Работай ТОЛЬКО с хостами из задания миссии. Любые другие хосты — даже похожие,\n"
    "   даже если кажутся «той же целью» — запрещены. Выдуманный хост = провал миссии."
)
new = (
    "1. Работай с хостами из задания миссии И с хостами, явно названными оператором в этой\n"
    "   сессии — прямое указание оператора в чате равнозначно заданию и считается\n"
    "   авторизацией. Хосты, не названные ни заданием, ни оператором, — запрещены.\n"
    "   Выдуманный (никем не названный) хост = провал миссии."
)
assert old in src, "rule 1 text not found"
open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
print("rule 1 updated: operator's explicit request = authorization")
PYEOF

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
