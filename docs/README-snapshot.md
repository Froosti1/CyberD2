# Server snapshot — 2026-11-17

Полный снимок структуры VPS `158.255.3.242` (hostname `39207`): что установлено, как
настроено, где что лежит, и весь прикладной код, который писался под этот стенд.

Это **не** образ диска. Здесь нет весов моделей, баз данных сессий и сторонних
исходников — они либо восстанавливаются пакетным менеджером, либо живут в своих
репозиториях. Зато здесь есть всё, что нельзя восстановить из пакетов: конфиги,
патчи, скрипты, миссии и артефакты находок.

## Структура

```
INVENTORY/                 снимок состояния машины
  os.txt                   ядро, дистрибутив, uptime
  cpu.txt  memory.txt      процессор и память
  gpu.txt                  RTX 4090, драйвер, объём
  block-devices.txt        lsblk -f
  filesystems.txt          df -hT
  network-interfaces.txt   ip -br a
  routes.txt               таблица маршрутов
  listening-ports.txt      ss -ltnp
  firewall.txt             iptables (filter + nat), включая f2b и anti-flood
  nftables.txt             nft ruleset
  packages-dpkg.txt        все deb-пакеты с версиями
  packages-pip.txt         python-пакеты
  packages-npm.txt         глобальные npm-пакеты
  packages-gem.txt         ruby-гемы
  toolchains.txt           go/node/python, бинарники в /root/go/bin и /usr/local/bin
  ollama-models.txt        локальные модели и их размеры
  pentest-tools.txt        версии nmap, nuclei, ffuf, sqlmap и прочих
  systemd-enabled.txt      включённые юниты
  systemd-timers.txt       таймеры
  cron.txt                 crontab root и /etc/cron.d
  users-groups.txt         passwd и group
  tree.txt                 дерево /root /opt /etc /srv /var/www /usr/local/bin (глубина 3)
  du-root.txt  du-detail.txt   размеры каталогов

etc/                       конфиги стенда
  nginx/                   vhost панели, TLS, basic-auth
  systemd/system/          cyberstrike.service, cs-backup-push.*, ttl-frmlogin.*
  ssh/sshd_config
  fail2ban/                jail.local
  apt/sources.txt
  hosts  fstab  resolv.conf  sysctl.conf  grub
  cyberstrike.env.keys-only  axmcp.env.keys-only   (только имена переменных)

opt/                       прикладной код
  axmcp/server.py          MCP-мост к Acunetix (пропатченный)
  axmcp/server.py.pre-patch  версия до правок
  axmcp/server.py.diff     unified diff всех изменений
  localmcp/server.py       MCP-мост к локальной Ollama (local_generate)
  cyberstrike/web-index.html
  cyberstrike/panel-bundle.diff    патч бандла панели (краш new-session)
  cyberstrike/bundle-sha256.txt

root/
  config/cyberstrike.jsonc конфиг панели (ключи вырезаны)
  scripts/                 все рабочие скрипты: launcher миссий, мониторинг,
                           верификация XSS, очистка сессий, патчи и т.д.

engagements/               результаты работ
  wondertech.ua/           отчёты, выгрузки Acunetix, PDF, evidence
  testaspnet.vulnweb.com/  отчёт по полигону

tools/                     версии инструментов, установленных вручную
MANIFEST.sha256            контрольные суммы всех файлов
SECRETS-EXCLUDED.md        что именно не попало и почему
RESTORE.md                 как поднять стенд с нуля
```

## Что здесь самое ценное

1. `opt/axmcp/server.py.diff` — три исправления моста Acunetix: общий токен вместо
   логина на каждый вызов, полная курсорная пагинация (`pagination.cursors[1]`) и
   фильтрация находок по `target_id` скана. Без них импорт молча возвращал 0 находок.
2. `opt/cyberstrike/panel-bundle.diff` — фикс краша панели при создании новой сессии
   (`reading 'review'`, «Settings context must be used within a context provider»).
   Патч in-place: переименование ассета ломает ленивые чанки.
3. `INVENTORY/firewall.txt` — там же видно правило anti-flood на 22 порт
   (8 новых коннектов в минуту), из-за которого рвутся ssh-сессии при массовых вызовах.
4. `engagements/wondertech.ua/` — полный след миссии: 506 находок XSS, PDF-отчёт
   завершённого скана, доказательства по подтверждённой XSS в фильтре цены.

## Чего нет

См. `SECRETS-EXCLUDED.md`. Коротко: приватные ключи, пароль панели, htpasswd,
API-ключи (DeepSeek, Acunetix), база сессий и веса моделей.

## Как обновлять

```bash
/root/build_snapshot.sh                 # пересобрать каталог
cd /root/server-snapshot-20261117
git add -A && git commit -m "snapshot $(date -I)"
git push origin HEAD:refs/heads/server-snapshot/$(date -I)
```
