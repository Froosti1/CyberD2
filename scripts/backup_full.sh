#!/bin/bash
# Полный бэкап стенда 194.247.183.45.
#
# Что входит: всё, что нельзя восстановить из пакетов и репозиториев —
# конфиги панели и nginx, юниты systemd, шим с патчами, скрипты, корпуса
# обучения, дамп базы, улики, отчёты, ключи доступа и последние LoRA-адаптеры.
#
# Что НЕ входит (и почему):
#   /root/merge            1,5 ТБ весов — пересобираются из базы + адаптера
#   /root/datasets/ext     188 МБ внешних данных — качаются скриптом
#   /root/datasets/glm53ext 768 МБ — то же
#   /usr/share/ollama/.ollama/models 797 ГБ — тянутся из манифеста тегов
#   node_modules, __pycache__, .git сторонних деревьев
#
# Архив кладётся в /root/backups, права 600: внутри приватные ключи.
set -u
STAMP=$(date -u +%Y%m%d-%H%M)
OUT=/root/backups
WORK=/root/backup-work
ARCH="$OUT/full-$STAMP.tar.gz"
LOG="$OUT/full-$STAMP.log"
KEEP_ADAPTERS="v39-lora v40-lora v41-lora sft22-lora"

mkdir -p "$OUT"
rm -rf "$WORK"; mkdir -p "$WORK/cs194"
C="$WORK/cs194"
: > "$LOG"
say() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

say "старт: $STAMP"

# ---------------------------------------------------------------- 1. конфиги
say "1. конфиги"
mkdir -p "$C/config"
cp -a /root/.config/cyberstrike "$C/config/" 2>/dev/null
cp -a /etc/nginx/nginx.conf "$C/config/" 2>/dev/null
mkdir -p "$C/config/nginx"
cp -a /etc/nginx/sites-available "$C/config/nginx/" 2>/dev/null
cp -a /etc/nginx/snippets "$C/config/nginx/" 2>/dev/null
# htpasswd — только имена пользователей, без хешей
[ -f /etc/nginx/.htpasswd_cyberstrike ] && \
  cut -d: -f1 /etc/nginx/.htpasswd_cyberstrike > "$C/config/htpasswd-users.txt"
# env — только имена переменных
for f in /etc/cyberstrike.env /etc/axmcp.env; do
  [ -f "$f" ] && sed 's/=.*/=<скрыто>/' "$f" > "$C/config/$(basename "$f").keys-only"
done
cp -a /etc/ssh/sshd_config "$C/config/" 2>/dev/null
cp -a /etc/fail2ban/jail.local "$C/config/" 2>/dev/null

# ---------------------------------------------------------------- 2. systemd
say "2. юниты systemd"
mkdir -p "$C/systemd"
for u in ollama llama-glm53 llm-shim-ollama llm-shim-llama shim-watch \
         cyberstrike cs-backup cs-health vulnlab aipaf-push; do
  for ext in service timer; do
    f="/etc/systemd/system/$u.$ext"
    [ -f "$f" ] && cp -a "$f" "$C/systemd/"
    d="/etc/systemd/system/$u.$ext.d"
    [ -d "$d" ] && cp -a "$d" "$C/systemd/"
  done
done
systemctl list-units --type=service --state=running --no-legend 2>/dev/null \
  | awk '{print $1}' > "$C/systemd/running-units.txt"

# ------------------------------------------------------------------ 3. шим
say "3. шим и патчи"
mkdir -p "$C/shim"
cp -a /opt/llm-shim/llm_shim.py "$C/shim/" 2>/dev/null
cp -a /opt/llm-shim/*.bak-* "$C/shim/" 2>/dev/null
mkdir -p "$C/shim/patches"
cp -a /root/patch_shim_*.py "$C/shim/patches/" 2>/dev/null

# --------------------------------------------------------------- 4. скрипты
say "4. скрипты"
mkdir -p "$C/scripts"
cp -a /root/*.py /root/*.sh "$C/scripts/" 2>/dev/null
# мусорные/временные — убрать
rm -f "$C/scripts"/*tmp*.py "$C/scripts"/_*.py 2>/dev/null

# ------------------------------------------------------------------ 5. база
say "5. дамп базы"
mkdir -p "$C/db"
sqlite3 /root/.local/share/cyberstrike/cyberstrike.db ".dump" 2>/dev/null \
  | gzip -9 > "$C/db/cyberstrike.sql.gz"
sqlite3 /root/.local/share/cyberstrike/cyberstrike.db \
  "select name from sqlite_master where type='table' order by name;" \
  > "$C/db/tables.txt" 2>/dev/null

# --------------------------------------------------------------- 6. корпуса
say "6. корпуса обучения"
mkdir -p "$C/datasets"
for d in /root/datasets/sft*; do
  [ -d "$d" ] && cp -a "$d" "$C/datasets/" 2>/dev/null
done

# ---------------------------------------------------------------- 7. улики
say "7. улики и отчёты"
mkdir -p "$C/evidence"
cp -a /root/evidence "$C/evidence/" 2>/dev/null
cp -a /root/retest "$C/evidence/" 2>/dev/null
cp -a /root/engagements "$C/evidence/" 2>/dev/null
mkdir -p "$C/reports"
cp -a /root/*.md "$C/reports/" 2>/dev/null
cp -a /home/user/*.md "$C/reports/" 2>/dev/null
cp -a /home/user/*.docx "$C/reports/" 2>/dev/null

# ----------------------------------------------------------------- 8. ключи
say "8. ключи доступа"
mkdir -p "$C/keys"
chmod 700 "$C/keys"
cp -a /root/.ssh/aipaf_deploy /root/.ssh/aipaf_deploy.pub "$C/keys/" 2>/dev/null
cp -a /root/.ssh/authorized_keys "$C/keys/" 2>/dev/null
# n2.key — ключ, которым подключается оператор. Он живёт не на сервере,
# поэтому скрипт ищет его в нескольких местах и, если нашёл, кладёт копию.
for k in /root/n2.key /root/.ssh/n2.key /home/user/n2.key; do
  if [ -f "$k" ]; then
    cp -a "$k" "$C/keys/n2.key"
    ssh-keygen -yf "$k" > "$C/keys/n2.key.pub" 2>/dev/null
    break
  fi
done
[ -f "$C/keys/n2.key.pub" ] || cp -a /home/user/n2.key.pub "$C/keys/" 2>/dev/null
chmod 600 "$C/keys"/* 2>/dev/null

# ------------------------------------------------------------------ 9. LoRA
say "9. LoRA-адаптеры (последние)"
mkdir -p "$C/lora"
for a in $KEEP_ADAPTERS; do
  [ -d "/root/train/$a" ] && cp -a "/root/train/$a" "$C/lora/" 2>/dev/null
done

# -------------------------------------------------------------- 10. инвентарь
say "10. инвентарь"
mkdir -p "$C/INVENTORY"
{
  echo "# Инвентарь на $(date -u +%F' '%T) UTC"
  echo; echo "## Хост"; hostname; uname -a
  echo; echo "## ОС"; . /etc/os-release; echo "$PRETTY_NAME"
  echo; echo "## CPU"; nproc
  echo; echo "## RAM"; free -g
  echo; echo "## Диск"; df -hT | grep -vE "tmpfs|loop"
  echo; echo "## GPU"; nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv
  echo; echo "## CUDA"; nvidia-smi 2>/dev/null | grep -i "CUDA Version"; nvcc --version 2>/dev/null | tail -1
  echo; echo "## Python"; python3 --version
} > "$C/INVENTORY/system.txt" 2>&1
pip3 list --format=freeze 2>/dev/null | head -300 > "$C/INVENTORY/pip.txt"
dpkg -l 2>/dev/null | awk '/^ii/{print $2"\t"$3}' > "$C/INVENTORY/packages.txt"
ollama list > "$C/INVENTORY/ollama-models.txt" 2>/dev/null
ss -lntp 2>/dev/null | awk 'NR>1{print $4, $6}' > "$C/INVENTORY/listening.txt"
systemctl list-timers --all --no-legend 2>/dev/null > "$C/INVENTORY/timers.txt"
crontab -l 2>/dev/null > "$C/INVENTORY/crontab.txt"

# ------------------------------------------------------- 11. что не вошло
cat > "$C/EXCLUDED.md" <<'EOF'
# Что намеренно не вошло в архив

| Путь | Объём | Почему | Как восстановить |
|---|---:|---|---|
| `/root/merge` | 1,5 ТБ | веса моделей после слияния LoRA | базовая модель + `lora/<тег>` через `merge_lora.py` |
| `/root/train/*` (кроме 4 адаптеров) | 38 ГБ | промежуточные чекпойнты | переобучение из `datasets/sft*` по `scripts/train_round.sh` |
| `/root/datasets/ext`, `/root/datasets/glm53ext` | 956 МБ | внешние данные, качаются скриптом | `scripts/fetch_sources.py` |
| `/usr/share/ollama/.ollama/models` | 797 ГБ | веса | `INVENTORY/ollama-models.txt` → `ollama pull` |
| `node_modules`, `__pycache__`, `.git` сторонних деревьев | — | восстанавливаются из пакетов | `npm i`, `pip install` |

## Скрыто внутри архива намеренно

- хеши паролей nginx (`htpasswd`) — оставлены только имена пользователей;
- значения `/etc/cyberstrike.env`, `/etc/axmcp.env` — оставлены только имена переменных.

## Включено, хотя это секреты

Приватные SSH-ключи (`keys/`) входят в архив, потому что без них восстановление
доступа невозможно. Архив имеет права 600 и не должен попадать в публичные места.
При переносе на GitHub каталог `keys/` исключается.
EOF

# --------------------------------------------------------------- 12. манифест
say "12. манифест и упаковка"
( cd "$C" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > "$C/MANIFEST.sha256"
cat > "$C/RESTORE.md" <<'EOF'
# Восстановление стенда из архива

## 0. Что нужно заранее

- Ubuntu 24.04, 4 × RTX 4090, драйвер NVIDIA (версия — в `INVENTORY/system.txt`);
- доступ к репозиториям пакетов;
- ключ SSH из `keys/`.

## 1. Пакеты и Python

```bash
# системные пакеты (список — в INVENTORY/packages.txt)
awk '{print $1}' INVENTORY/packages.txt | xargs apt-get install -y --no-install-recommends
# python-стек
pip3 install -r INVENTORY/pip.txt
```

## 2. Модели

```bash
curl -fsSL https://ollama.com/install.sh | sh
while read -r name _; do
  [ "$name" = "NAME" ] || ollama pull "$name"
done < INVENTORY/ollama-models.txt
```

Модели GLM-5.3 в Ollama нет — она в llama.cpp, шарды GGUF качаются отдельно
(см. `config/` и юнит `llama-glm53.service`).

## 3. Конфиги

```bash
cp -a config/cyberstrike ~/.config/
cp -a config/nginx/sites-available/* /etc/nginx/sites-available/
cp -a config/sshd_config /etc/ssh/sshd_config
cp -a config/jail.local /etc/fail2ban/
cp -a systemd/*.service systemd/*.timer /etc/systemd/system/
cp -a systemd/*.d /etc/systemd/system/ 2>/dev/null
systemctl daemon-reload
```

**Пароль панели задать заново**: `htpasswd -c /etc/nginx/.htpasswd_cyberstrike cyberstrike`
(хеш в архив не включён).

## 4. Шим

```bash
mkdir -p /opt/llm-shim && cp -a shim/llm_shim.py shim/*.bak-* /opt/llm-shim/
systemctl restart llm-shim-ollama llm-shim-llama
```

Патчи в `shim/patches/` уже применены к `llm_shim.py`; они оставлены для истории.

## 5. База

```bash
gunzip -c db/cyberstrike.sql.gz | sqlite3 ~/.local/share/cyberstrike/cyberstrike.db
```

## 6. Ключи

```bash
install -m 600 keys/n2.key ~/.ssh/n2.key
install -m 644 keys/n2.key.pub ~/.ssh/n2.key.pub
install -m 600 keys/aipaf_deploy ~/.ssh/aipaf_deploy
cat keys/authorized_keys >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
```

## 7. LoRA и корпуса

```bash
cp -a lora/* /root/train/
cp -a datasets/* /root/datasets/
```

## 8. Проверка

```bash
systemctl start ollama cyberstrike
curl -s http://127.0.0.1:4096/config/providers | head -c 300
bash scripts/regress.py            # ожидается 7/7
python3 scripts/bench_clean.py --models glm-4.7-flash-cyber:latest --runs 2
```

Ожидаемые значения — в `reports/`: боевая модель 16/20 на чистом приборе,
проба суждения 2/3.
EOF

tar -czf "$ARCH" -C "$WORK" cs194 2>>"$LOG"
rc=$?
size=$(stat -c %s "$ARCH" 2>/dev/null || echo 0)
say "архив: $ARCH ($((size/1024/1024)) МБ), код tar=$rc"
chmod 600 "$ARCH"
echo "$ARCH" > "$OUT/latest.txt"

# проверка целостности
say "проверка целостности"
if tar -tzf "$ARCH" >/dev/null 2>&1; then
  n=$(tar -tzf "$ARCH" | wc -l)
  say "OK: $n записей читаются"
else
  say "ОШИБКА: архив не читается"
fi

rm -rf "$WORK"
say "готово"
