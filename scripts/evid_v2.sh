#!/bin/bash
# Обёртка улик: принимает оба контракта.
#
#   /root/evid.sh <baseline_url> <exploit_url> [marker]
#   /root/evid.sh <session_id> <baseline_url> <exploit_url> [marker]
#
# Зачем: AGENTS.md требует форму с двумя адресами (sid берётся из
# /root/current_sid.txt), а промпт миссии исторически показывал четыре
# аргумента. Наблюдено 03.12 (s10m1): модель передала sid первым аргументом,
# адреса сдвинулись, скрипт вернул USAGE_ERROR, улики не собраны, миссия
# осталась без регистрации. Теперь лишний sid распознаётся и отбрасывается.
set -u

SID_FILE="$(cat /root/current_sid.txt 2>/dev/null || true)"

is_url() {
  case "$1" in
    http://*|https://*) return 0 ;;
    *) return 1 ;;
  esac
}

ARGS=("$@")

# Если первый аргумент — не URL, а похож на session id (ses_...), отбрасываем его.
if [ "${#ARGS[@]}" -ge 3 ] && ! is_url "${ARGS[0]}"; then
  case "${ARGS[0]}" in
    ses_*) ARGS=("${ARGS[@]:1}") ;;
  esac
fi

if [ "${#ARGS[@]}" -lt 2 ]; then
  echo "usage: evid.sh [session_id] <baseline_url> <exploit_url> [marker]"
  exit 2
fi

if ! is_url "${ARGS[0]}" || ! is_url "${ARGS[1]}"; then
  echo "USAGE_ERROR: нужны два URL — baseline и exploit."
  echo "Получено: baseline='${ARGS[0]}' exploit='${ARGS[1]}'"
  echo "Формат: evid.sh <baseline_url> <exploit_url> [marker] (session id берётся автоматически)"
  exit 2
fi

if [ -z "$SID_FILE" ]; then
  echo "EVID_NO_SESSION: /root/current_sid.txt пуст, улики не собраны"
  exit 3
fi

exec python3 /root/evidence_ingest.py "$SID_FILE" "${ARGS[@]}"
