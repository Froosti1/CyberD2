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
