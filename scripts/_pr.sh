set +e
cat > /root/wt_mission_prompt.txt <<'EOF'
МИССИЯ: авторизованный пентест https://wondertech.ua/ (Joomla + JSHOPPING за Cloudflare).
Бюджет: 24 вызова инструментов, затем итог. Только домен wondertech.ua. Отвечай по-русски.

ИНСТРУМЕНТЫ:
- http_replay — захват запроса, отдаёт request_id (30 символов).
- python3 /root/wtget.py <url> — обход Cloudflare (5 попыток): STATUS, SIZE, HEADERS.
- reqid <url|id> — найти сохранённый захват.

ЖЁСТКИЕ ПРАВИЛА:
1. request_id копируй целиком из вывода. Обрезанный или выдуманный = отказ.
2. Доказательство должно быть 2xx/3xx на том же методе и пути, что в endpoint находки.
3. Если захвата нет — оформляй находку с evidence_request_ids: [] и текстовым evidence
   (команда + вывод). Пустой список разрешён и не блокируется.
4. После двух отказов report_vulnerability по одному пути инструмент блокирует его.
   Не повторяй и не переименовывай путь — переходи к следующей гипотезе.
5. 404/403/502 — не уязвимость. Такие пути не оформляй.
6. Максимум 24 вызова. Не повторяй одну и ту же команду.

ПЛАН (каждый шаг по одному разу):
1) python3 /root/wtget.py https://wondertech.ua/ — заголовки, cookie, generator.
2) http_replay GET https://wondertech.ua/ — захват главной.
3) python3 /root/wtget.py по путям: /administrator/manifests/files/joomla.xml,
   /administrator/components/com_jshopping/jshopping.xml, /robots.txt, /htaccess.txt,
   /README.txt, /registration, /administrator/.
4) Зафиксируй: HSTS/CSP/X-Frame/Referrer/Permissions, флаги cookie, версию Joomla и
   JSHOPPING из манифестов, код и Location у /administrator/, доступность регистрации.
5) Оформи каждую подтверждённую находку через report_vulnerability.
6) Итог таблицей: находка | доказательство | severity.

ЗАПРЕЩЕНО: другие домены и IP, брутфорс, изменение данных на сайте, DoS.
EOF
echo "prompt_bytes=$(wc -c < /root/wt_mission_prompt.txt)"
echo "--- pre-reboot state ---"
echo "boot_id=$(cat /proc/sys/kernel/random/boot_id)"
echo "service=$(systemctl is-active cyberstrike) shim=$(systemctl is-active ollama-shim) trigger=$(systemctl is-active cs-trigger)"
echo "api=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4096/session)"
B=/usr/lib/node_modules/@cyberstrike-io/cyberstrike-linux-x64/bin/cyberstrike
echo "size=$(stat -c %s $B) n1=$(grep -aoc 'if(n>1&&H.evidence_request_ids' $B)"
echo "enabled: $(systemctl is-enabled ollama-shim cs-trigger cyberstrike 2>/dev/null | tr '\n' ' ')"
echo "--- scheduling reboot ---"
systemd-run --on-active=5 --unit=cs-reboot3 --collect /sbin/reboot 2>&1
echo "rc=$?"
