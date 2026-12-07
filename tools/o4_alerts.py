#!/usr/bin/env python3
"""O4: локальные алерты healthcheck без внешнего вебхука + /etc/cs-alert.env."""
import os, shutil, stat, time

HC = "/usr/local/sbin/cs-healthcheck.sh"
ENVF = "/etc/cs-alert.env"
bak = HC + ".bak-" + time.strftime("%Y%m%d-%H%M%S")

src = open(HC, encoding="utf-8").read()

old = '''if [ ${#FAILS[@]} -gt 0 ] && [ -r /etc/cs-alert.env ]; then
  # shellcheck disable=SC1091
  . /etc/cs-alert.env
  if [ -n "${CS_ALERT_WEBHOOK:-}" ]; then
    curl -sS -m 10 -X POST -H 'Content-Type: application/json' \\
      -d "{\\"text\\":\\"CyberStrike $(hostname): ${STATUS}\\"}" "$CS_ALERT_WEBHOOK" >/dev/null 2>&1 || true
  fi'''

new = '''if [ ${#FAILS[@]} -gt 0 ]; then
  [ -r /etc/cs-alert.env ] && . /etc/cs-alert.env
  # локальный алерт всегда: файл + флаг для панели/мониторинга
  printf '%s %s\\n' "$(date -Is)" "$STATUS" >> /var/log/cs-alert.log
  printf '%s\\n' "$STATUS" > /var/run/cs-alert.flag
  if [ -n "${CS_ALERT_WEBHOOK:-}" ]; then
    curl -sS -m 10 -X POST -H 'Content-Type: application/json' \\
      -d "{\\"text\\":\\"CyberStrike $(hostname): ${STATUS}\\"}" "$CS_ALERT_WEBHOOK" >/dev/null 2>&1 || true
  fi
else
  rm -f /var/run/cs-alert.flag
fi'''

if old not in src:
    print("PATTERN NOT FOUND — файл не изменён")
    raise SystemExit(2)

shutil.copy2(HC, bak)
src = src.replace(old, new)
open(HC, "w", encoding="utf-8").write(src)
os.chmod(HC, 0o755)

env = """# CyberStrike alert settings (O4)
# Пороги проверки
CS_THRESH_TEMP=85
CS_THRESH_DISK=85
# Внешний вебхук (Slack/Teams/свой endpoint). Пусто = только локальный алерт.
CS_ALERT_WEBHOOK=
# Опционально: Telegram
# CS_ALERT_TG_TOKEN=
# CS_ALERT_TG_CHAT=
"""
open(ENVF, "w", encoding="utf-8").write(env)
os.chmod(ENVF, 0o644)
print("patched:", HC, "backup:", bak)
print("env written:", ENVF)
