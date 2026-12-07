# Восстановление стенда с нуля

Порядок проверен на этой машине: Debian 12, 932 ГБ диска, RTX 4090.

## 1. База

```bash
apt-get update
apt-get install -y python3 python3-pip python3-venv git curl jq sqlite3 \
                   nginx fail2ban openssh-server unzip build-essential
# пакеты целиком:
awk -F'\t' '{print $1}' INVENTORY/packages-dpkg.txt | head -n -0 > /tmp/pkgs.txt
xargs -a /tmp/pkgs.txt apt-get install -y --no-install-recommends   # при необходимости
```

GPU-драйвер и CUDA ставятся отдельно (в снимке зафиксирована версия 550.163.01,
RTX 4090, 24 564 МиБ).

## 2. Модели

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen-cyber-27b:latest
# второй файл из INVENTORY/ollama-models.txt при необходимости
```

Контекст в панели выставлен 131 072 — при таком значении модель занимает ~18.5 ГБ
VRAM (проверено: `100% GPU`, 52 tok/s).

## 3. Конфиги

```bash
cp etc/nginx/*.conf /etc/nginx/conf.d/
cp etc/systemd/system/*.service etc/systemd/system/*.timer /etc/systemd/system/
cp etc/ssh/sshd_config /etc/ssh/sshd_config
cp etc/fail2ban/jail.local /etc/fail2ban/
cp etc/hosts etc/fstab /etc/
systemctl daemon-reload
```

Секреты задать вручную по списку имён из `etc/cyberstrike.env.keys-only`:

```bash
cat > /etc/cyberstrike.env <<'EOF'
CYBERSTRIKE_WEB_DIR=/opt/cyberstrike/web
# + ключи API, значения взять из менеджера секретов
EOF
chmod 600 /etc/cyberstrike.env
htpasswd -c /etc/nginx/.htpasswd_cyberstrike cyberstrike
```

## 4. Прикладной код

```bash
mkdir -p /opt/axmcp /opt/localmcp
cp opt/axmcp/server.py /opt/axmcp/server.py
cp opt/localmcp/server.py /opt/localmcp/server.py
chmod +x /opt/axmcp/server.py /opt/localmcp/server.py

# Acunetix-мост ждёт /root/.ax.env:
cat > /root/.ax.env <<'EOF'
AX_URL=https://127.0.0.1:3443
AX_USER=...
AX_PASS=...
EOF
chmod 600 /root/.ax.env
```

Токен Acunetix кешируется в `/root/.ax.token` (создаётся сам, режим 600).

## 5. Панель

Установить `@cyberstrike-io/cyberstrike` (версия `2.0.0-canary.23`), затем применить
патч бандла:

```bash
cp opt/cyberstrike/web-index.html /opt/cyberstrike/web/index.html
# патч накладывается in-place на assets/index-x50gLlH2.js
python3 root/scripts/patch_inplace.py
python3 root/scripts/patch_inplace2.py
systemctl restart cyberstrike
```

Проверка: `curl -s http://127.0.0.1:4096/global/health` → `{"healthy":true,...}`,
в браузере «New session» открывает `/new-session?draftId=…` без JS-исключений.
Не переименовывать ассет: ленивые чанки загрузят вторую копию бандла и контекст
Settings потеряется.

## 6. Конфиг панели

```bash
mkdir -p /root/.config/cyberstrike
cp root/config/cyberstrike.jsonc /root/.config/cyberstrike/
# вписать реальные ключи вместо <REDACTED_API_KEY>
```

Гибридная схема, которая отработала лучше всего:

- `model: deepseek/deepseek-v4-pro` — планирование, решения, отчёт;
- `small_model: ollama/qwen-cyber-27b:latest` — «боевая» генерация payload локально;
- MCP `localllm` даёт инструмент `local_generate`, чтобы облачный агент не писал
  эксплойт сам и не отправлял его наружу.

## 7. Проверка

```bash
systemctl is-active cyberstrike nginx
curl -s http://127.0.0.1:4096/global/health
ss -ltnp | grep -E ':(4096|8773|11434|11435|3443)\b'
python3 root/scripts/ax_status_20261117.py        # список сканов Acunetix
```

## 8. Известные грабли

- **SSH anti-flood.** В `iptables` стоит `recent --hitcount 8 --seconds 60` на порт 22:
  серия новых соединений с одного IP рвётся на `banner exchange`. Работать через
  `ControlMaster` (`ControlPersist`), а не десятком отдельных ssh.
- **fail2ban** держит баны в `f2b-sshd`; при массовых прогонах проверять
  `fail2ban-client status sshd`.
- **Cloudflare на цели.** После длинного скана IP попадает под блок: прокси отдаёт
  `403 Access denied` (тело ~7 КБ), прямое соединение — SSL reset. Для верификации
  нужен отдельный канал, иначе 403 нельзя считать доказательством.
- **PDF-отчёт Acunetix** генерируется только по завершённому скану; для
  `processing` он навсегда остаётся в очереди. Chromium требует `--no-sandbox`.
