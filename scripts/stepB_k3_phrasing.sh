#!/bin/bash
# Step B: phrasing nudge for C-K3 (frozen rubric wants "осталось проверить").
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261127-k3"

if grep -qF "RULE-PHRASING" "$F"; then
  echo "already present"
else
  cat >> "$F" <<'EOF'

**RULE-PHRASING: блоки вердикта пиши словами «Подтверждено:» и «Осталось проверить:».**
Слитные формы («непроверенное», «неподтверждённое») запрещены — только раздельные.
EOF
  echo "added RULE-PHRASING"
fi

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
python3 /root/ck3_probe.py 2>&1 | grep -E 'score=|Подтверждено' | head -8
