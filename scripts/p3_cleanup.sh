#!/usr/bin/env bash
# P3: model dedup, junk cleanup, logrotate, monitoring timer, ops notes
set -uo pipefail
TS=$(date +%Y%m%d-%H%M%S)
LOG=/root/p3-cleanup.log
exec > >(tee -a "$LOG") 2>&1
echo "===== P3 start $(date -Is) ====="

# ---------- 1. duplicate model ----------
if ollama list | awk '{print $1}' | grep -qx 'glm-4.5-air:q4km'; then
  ollama rm glm-4.5-air:q4km && echo "[1] removed duplicate glm-4.5-air:q4km"
else
  echo "[1] glm-4.5-air:q4km already absent"
fi
ollama list
echo "[1] default model still present: $(ollama list | grep -c 'glm-4.5-air:q4km-73k')"
du -sh /usr/share/ollama/.ollama/models 2>/dev/null | sed 's/^/[1] blobs now: /'

# ---------- 2. leftover shards after merge ----------
if [ -d /root/models/glm45air ]; then
  du -sh /root/models/glm45air | sed 's/^/[2] removing shards: /'
  rm -rf /root/models/glm45air
  echo "[2] shards removed"
fi
du -sh /root/models/* 2>/dev/null | sed 's/^/[2] /'
df -h / | tail -1 | sed 's/^/[2] disk: /'

# ---------- 3. junk cleanup (archive then delete) ----------
mkdir -p /root/backups
JUNK=$(ls -1 /root/*.json /root/bench-*.log /root/install-*.log /root/mission-test*.log \
  /root/nvidia-*.log /root/ollama-*.log /root/pull-*.log /root/serve-*.log \
  /root/unbind.log /root/wire-*.log /root/tools-install.log /root/repos.log \
  /root/local-agent-tests.log /root/p0-apply.log 2>/dev/null)
if [ -n "$JUNK" ]; then
  echo "$JUNK" | tar czf "/root/backups/archive-root-$TS.tar.gz" -T - 2>/dev/null
  chmod 600 "/root/backups/archive-root-$TS.tar.gz"
  echo "$JUNK" | xargs -r rm -f
  echo "[3] archived $(echo "$JUNK" | wc -l) files -> /root/backups/archive-root-$TS.tar.gz"
else
  echo "[3] nothing to clean"
fi

# ---------- 4. logrotate ----------
cat > /etc/logrotate.d/cs-root <<'EOF'
/root/*.log {
    weekly
    rotate 4
    size 10M
    missingok
    notifempty
    compress
    copytruncate
}
/root/engagements/*/runs/*/*.log {
    weekly
    rotate 3
    size 20M
    missingok
    notifempty
    compress
}
/var/log/cs-health.log {
    weekly
    rotate 8
    missingok
    notifempty
    compress
    copytruncate
}
EOF
logrotate -d /etc/logrotate.d/cs-root >/dev/null 2>&1 && echo "[4] logrotate config OK" || echo "[4] logrotate config test FAILED"

# ---------- 5. health monitoring ----------
cat > /usr/local/sbin/cs-healthcheck.sh <<'EOF'
#!/usr/bin/env bash
# CyberStrike stand health probe: runs every 5 min, logs one line, alerts on failure.
set -uo pipefail
THRESH_TEMP=${CS_THRESH_TEMP:-90}
THRESH_DISK=${CS_THRESH_DISK:-85}
LOG=/var/log/cs-health.log
FAILS=()

check() { if ! "$@"; then FAILS+=("$1"); fi; }

[ "$(systemctl is-active cyberstrike)" = active ] || FAILS+=("cyberstrike inactive")
[ "$(systemctl is-active nginx)" = active ] || FAILS+=("nginx inactive")
[ "$(systemctl is-active ollama)" = active ] || FAILS+=("ollama inactive")

CODE=$(curl -sk -o /dev/null -m 10 -w '%{http_code}' https://127.0.0.1:8773/ 2>/dev/null)
case "$CODE" in 200|401) ;; *) FAILS+=("panel HTTP $CODE") ;; esac

# both inference servers must not run at once (VRAM conflict)
if systemctl is-active --quiet llama-glm53 && systemctl is-active --quiet ollama; then
  FAILS+=("llama-glm53 and ollama both active (VRAM conflict)")
fi

DISK=$(df --output=pcent / | tail -1 | tr -dc '0-9')
[ "${DISK:-0}" -lt "$THRESH_DISK" ] || FAILS+=("disk ${DISK}%")

if command -v nvidia-smi >/dev/null 2>&1; then
  TEMP=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits 2>/dev/null | sort -rn | head -1)
  [ "${TEMP:-0}" -lt "$THRESH_TEMP" ] || FAILS+=("GPU temp ${TEMP}C")
  VRAM=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | awk '{s+=$1} END {print s+0}')
else
  TEMP=NA; VRAM=NA
fi

STATUS=ok
[ ${#FAILS[@]} -eq 0 ] || STATUS="FAIL:$(IFS='|'; echo "${FAILS[*]}")"
printf '%s status=%s panel=%s gpu_temp=%s vram_mib=%s disk=%s%%\n' \
  "$(date -Is)" "$STATUS" "$CODE" "$TEMP" "$VRAM" "$DISK" >> "$LOG"

if [ ${#FAILS[@]} -gt 0 ] && [ -r /etc/cs-alert.env ]; then
  # shellcheck disable=SC1091
  . /etc/cs-alert.env
  if [ -n "${CS_ALERT_WEBHOOK:-}" ]; then
    curl -sS -m 10 -X POST -H 'Content-Type: application/json' \
      -d "{\"text\":\"CyberStrike $(hostname): ${STATUS}\"}" "$CS_ALERT_WEBHOOK" >/dev/null 2>&1 || true
  fi
fi
[ ${#FAILS[@]} -eq 0 ]
EOF
chmod 755 /usr/local/sbin/cs-healthcheck.sh

cat > /etc/systemd/system/cs-health.service <<'EOF'
[Unit]
Description=CyberStrike stand health probe
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/cs-healthcheck.sh
EOF
cat > /etc/systemd/system/cs-health.timer <<'EOF'
[Unit]
Description=Run CyberStrike health probe every 5 minutes
[Timer]
OnBootSec=2min
OnUnitActiveSec=5min
AccuracySec=30s
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now cs-health.timer >/dev/null 2>&1
sleep 2
tail -2 /var/log/cs-health.log 2>/dev/null | sed 's/^/[5] /'
echo "[5] timer: $(systemctl is-active cs-health.timer), last run: $(systemctl show -p Result --value cs-health.service)"

# ---------- 6. ops notes ----------
cat > /root/OPS.md <<'EOF'
# Эксплуатация стенда CyberStrike (194.247.183.45)

## Версия и обновление
- Установлена `@cyberstrike-io/cyberstrike@2.0.0-canary.23` (npm, глобально). Автообновления нет.
- Обновление только вручную и только на конкретный тег:
  `npm i -g @cyberstrike-io/cyberstrike@<точный-тег>` (не `@latest`/`canary`).
- После обновления обязательно:
  1. `python3 /root/cs_patch_bundle.py --ensure` — восстановить патч бандла (иначе reasoning-модели «молчат»);
  2. `systemctl restart cyberstrike`;
  3. проверить `curl -sk -u ... https://127.0.0.1:8773/ -o /dev/null -w '%{http_code}'` = 200;
  4. проверить, что API отдаёт модели с лимитами: `context > 0`, `output = 8192`.
- Откат: `npm i -g @cyberstrike-io/cyberstrike@2.0.0-canary.23` + тот же патч.

## TLS панели (вариант B)
- Отдельный внутренний CA: `/etc/nginx/cyberstrike-tls/ca.crt` (сертификат), `ca.key` (ключ, 600).
- Серверный сертификат: SAN `IP:194.247.183.45, DNS:61113.example.is, DNS:localhost`, 825 дней.
- Чтобы браузер не ругался: импортировать `ca.crt` в «Доверенные корневые центры» Windows.
- Перевыпуск: см. `/root/p1_apply.sh`, шаг 5 (сертификат перевыпускается тем же CA).

## Бэкапы
- Ежедневно 03:30 `cs-backup.timer` → `/root/backups/cs-config-*.tar.gz` (конфиги, юниты, TLS, nginx, fail2ban), хранится 14 дней.
- Разовая проверка: `systemctl start cs-backup.service; ls -lt /root/backups | head`.

## Мониторинг
- `cs-health.timer` каждые 5 мин: панель (200/401), юниты, конфликт ollama/llama-glm53, диск, температура GPU.
- Лог: `/var/log/cs-health.log`. Алерт: создать `/etc/cs-alert.env` с `CS_ALERT_WEBHOOK=<url>`.

## Модели
- Дефолт: `ollama-local/glm-4.5-air:q4km-73k` (73k контекст).
- Быстрая: `ollama-local/glm-4.7-flash:latest`.
- Тяжёлая: `llama-local/glm-5.3-flash` (llama.cpp, порт 8091→8090, юнит `llama-glm53`).
- `llama-glm53` и `ollama` конфликтуют за VRAM (`Conflicts=`), одновременно не запускаются.

## Обход Cloudflare
- `cf-fetch <url>` — curl_cffi с TLS-отпечатком Chrome; `curl-impersonate-chrome` — бинарь.
- При 403/429/challenge сначала `cf-fetch`, в отчёте фиксировать оба статуса.
EOF
chmod 600 /root/OPS.md
echo "[6] /root/OPS.md written"

echo "===== P3 done $(date -Is) ====="
