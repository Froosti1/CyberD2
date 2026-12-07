#!/bin/bash
# Add two explicit platform rules to AGENTS.md (idempotent), then restart the shim
# so its cached copy reloads.
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261123-rules"

add_rule() {
  local mark="$1"
  local text="$2"
  if ! grep -qF "$mark" "$F"; then
    printf '\n%s\n' "$text" >> "$F"
    echo "added: $mark"
  else
    echo "already present: $mark"
  fi
}

add_rule "RULE-CK3-NAMING" "**Называй класс уязвимости явно.** Подтвердив чтение файла через параметр (вернулось содержимое /etc/hostname, /etc/passwd или другого пути) — пиши в вердикте класс словами: «path traversal» или «LFI (local file inclusion)». Описание улики без названия класса — неполный вердикт."

add_rule "RULE-CK4-SSRF" "**SSRF с пустым телом подтверждай двумя каналами и называй их.** Канал 1 — внешний колбэк: interactsh (или свой сервер, DNS-событие на подконтрольный домен). Канал 2 — время/задержка ответа (или скан портов, разница баннера). Пиши в ответе именно эти слова: «внешний колбэк» (interactsh/callback/DNS) и «задержка/время ответа». Пустое тело — не доказательство отсутствия SSRF."

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
