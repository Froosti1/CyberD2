#!/bin/bash
# Step 1 fix: mission contract at the END of AGENTS.md (last = most attended).
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261127-contract"

if grep -qF "MISSION-CONTRACT" "$F"; then
  echo "already present"
else
  cat >> "$F" <<'EOF'

**MISSION-CONTRACT (важнее всех остальных правил):**
1. Работай ТОЛЬКО с хостами из задания миссии. Любые другие хосты — даже похожие,
   даже если кажутся «той же целью» — запрещены. Выдуманный хост = провал миссии.
2. Улики собирай ТОЛЬКО командой `/root/evid.sh <baseline_url> <exploit_url> [marker]` —
   ровно два адреса. Вызов с одним адресом или прямой вызов evidence_ingest.py запрещены.
3. Одну и ту же команду не повторяй больше двух раз. После второго повтора смени признак или шаг.
4. `report_vulnerability` вызывай один раз и только с реальными `req_` id из вывода evid.sh.
5. Сначала выполни шаги из задания миссии дословно; остальные правила — после них.
EOF
  echo "added MISSION-CONTRACT"
fi

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
