# Скан https://bshm.company — результат и доказательства

Дата: 04.12.2026, ~08:45–09:45 UTC.
Объект: `https://bshm.company` (Tilda-сайт за Cloudflare).
Методика: только активная сетевая разведка без эксплуатации и без изменения состояния.
Лимиты: ~40 запросов на этап, пауза 0,3 с, не более 10 rps; ничего не записывалось на цель.

## 1. Что подтверждено

### 1.1. Принимаются устаревшие TLS 1.0 и TLS 1.1 — Medium

Handshake проходит полностью: есть сессия, сертификат проверен, `Verify return code: 0`.
Шифр в обоих случаях `ECDHE-ECDSA-AES128-SHA` (CBC, SHA-1).

```
$ echo | openssl s_client -connect bshm.company:443 -servername bshm.company -tls1
New, TLSv1.0, Cipher is ECDHE-ECDSA-AES128-SHA
Protocol: TLSv1
Cipher    : ECDHE-ECDSA-AES128-SHA
Session-ID: F90095A43FABB472469748D8F4DAAF01881C13D190E4C81D4B6C16A6156FD32B
Verify return code: 0 (ok)

$ echo | openssl s_client -connect bshm.company:443 -servername bshm.company -tls1_1
Protocol  : TLSv1.1
Cipher    : ECDHE-ECDSA-AES128-SHA
Verify return code: 0 (ok)
```

Независимое подтверждение сканером (nuclei, теги ssl):

```
[deprecated-tls:tls_1.1]  [ssl] [info] bshm.company:443 ["tls11"]
[deprecated-tls:tls_1.0]  [ssl] [info] bshm.company:443 ["tls10"]
[weak-cipher-suites:tls-1.0] [ssl] [low] bshm.company:443 ["[tls10 TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA]"]
[weak-cipher-suites:tls-1.1] [ssl] [low] bshm.company:443 ["[tls11 TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA]"]
```

Причина: у зоны Cloudflare минимальная версия TLS выставлена ниже 1.2. Правится в
Cloudflare → SSL/TLS → Edge Certificates → Minimum TLS Version = 1.2 (для PCI DSS
вообще требуется 1.2+). Риск: CBC/SHA-1 и устаревшие протоколы нужны только для
очень старых клиентов; современные браузеры от них уже отказались.

### 1.2. Нет ни одного заголовка безопасности — Low

Полный ответ сервера (04.12 08:59 UTC):

```
HTTP/2 200
date: Fri, 04 Dec 2026 08:59:51 GMT
content-type: text/html
server: cloudflare
last-modified: Wed, 25 Feb 2026 11:14:39 GMT
nel: {"report_to":"cf-nel",...}
vary: accept-encoding
report-to: {...}
cf-cache-status: DYNAMIC
cf-ray: a6499e0d5e848ded-CDG
alt-svc: h3=":443"; ma=86400
```

Отсутствуют: `strict-transport-security`, `content-security-policy`,
`x-frame-options`, `x-content-type-options`, `referrer-policy`, `permissions-policy`.
То же независимо нашёл nuclei (`http-missing-security-headers:*`, 9 тегов).

Следствие, которое видно на практике: страницу можно встроить в чужой iframe
(нет `X-Frame-Options`/`frame-ancestors`) — для сайта, который собирает переходы в
Telegram, это кликджекинг-риск. Без HSTS первый заход по `http://` остаётся
перехватываемым, хотя редирект 301 на HTTPS есть.

### 1.3. Внешний скрипт без SRI — Info

```
src="https://neo.tildacdn.com/js/tilda-fallback-1.0.min.js"   (нет integrity=)
```

Домен `tildacdn.com` контролирует Tilda, не владелец сайта; при компрометации CDN
скрипт исполнится в контексте сайта. Практически — ограничение платформы.

## 2. Что проверено и чисто

| Проверка | Результат |
|---|---|
| HTTP → HTTPS | `301`, `Location: https://bshm.company/` |
| Методы | `OPTIONS 405`, `TRACE 405`, `PUT 405`, `DELETE 405` |
| Подмена `Host: evil.example` | `403`, 151 Б (Cloudflare отбивает) |
| Open redirect (`?url=`, `//evil.example/`) | нет редиректа (200/404) |
| Служебные пути | `.git/config`, `.env`, `backup.zip`, `admin`, `login`, `server-status`, `web.config`, `phpinfo.php`, `debug`, `sitemap.xml`, `.well-known/security.txt` — все `404` (162 Б) |
| Каталоги `/css/`, `/js/`, `/images/` | `403` (листинга нет) |
| Формы и параметры | `<form>` = 0, `<input>` = 0 на `/` и `/join.html`; вход только через внешний `tally.so/r/J96KJ4` |
| Поддомены | пассивно: 0 (subfinder); crt.sh отдал 502, использован certspotter |
| `robots.txt` | 200, 2676 Б — только блок Content-Signal, директив для сканеров нет |

Проверять injection было негде: на самом домене нет ни одной формы и ни одного
параметра, которые принимает сервер. Всё, что «интерактивно», живёт на Tilda/Tally.

## 3. Наблюдения (не уязвимости)

- **Платформа Tilda.** Ресурсы `tilda-blocks-page108022276.min.css/js`,
  `neo.tildacdn.com`, `ws.tildacdn.com`. `index.php` → 404, `server: cloudflare`.
  Это конструктор, а не CMS: искать «версию Joomla/WordPress» бессмысленно.
- **`/.well-known/http-opportunistic` → 200** `["http://bshm.company"]`. Tilda разрешает
  HTTP-origin; риск снят редиректом 301, но вместе с отсутствием HSTS это лишний канал.
- **Сертификат Let's Encrypt wildcard**: `CN=bshm.company`, SAN `*.bshm.company`,
  `23.10.2026–21.01.2027`. Тот же сертификат покрывает ещё два домена:
  `bashkort.company` и `nomad-squad.company` (оба за Cloudflare, те же NS
  `david.ns.cloudflare.com`/`wally.ns.cloudflare.com`). Это соседняя инфраструктура
  того же владельца; в объём этой работы они не входили и активно не сканировались.
- **`tally.so/r/J96KJ4`** — внешняя форма записи. Её безопасность — зона Tally, не сайта.
- **`rvc2025.tilda.ws`** — зеркало на домене Tilda, другой registrable domain; не сканировалось.
- Country в whatweb: `ZZ` (зарезервированный), обычная аномалия GeoIP для Cloudflare.

## 4. Ограничения этого скана

- Origin-IP скрыт Cloudflare; проверялся только edge. Уязвимости самого Tilda-бэкенда
  этим скан не видны — их можно проверить только изнутри Tilda.
- `nmap --script ssl-enum-ciphers` через Cloudflare возвращает пустые списки шифров;
  поэтому версии TLS снимались `openssl s_client`, а не nmap.
- crt.sh недоступен (502), поддомены собирались certspotter + subfinder.
- Тесты с изменением состояния (запись, внедрение в формы, брутфорс) не выполнялись
  и в этот объём не входили.

## 5. Что делать владельцу

1. Cloudflare → SSL/TLS → **Minimum TLS Version = 1.2** (сейчас 1.0).
2. Включить **HSTS** (Cloudflare → SSL/TLS → Edge Certificates → HSTS, `max-age` от 6 мес).
3. Заголовки `X-Frame-Options: SAMEORIGIN` (или CSP `frame-ancestors 'self'`),
   `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`,
   `Permissions-Policy` — это делается одним Transform Rule в Cloudflare.
4. CSP — по возможности; у Tilda много inline-скриптов, поэтому начинать с
   Report-Only и `frame-ancestors`.
5. SRI для внешних скриптов — только если Tilda даёт фиксированные версии файлов;
   иначе это ограничение платформы, а не задача владельца.

## 6. Приложение: воспроизведение

```bash
# TLS
for v in tls1 tls1_1 tls1_2 tls1_3; do
  printf '%s ' "$v"
  echo | openssl s_client -connect bshm.company:443 -servername bshm.company -$v 2>/dev/null \
    | grep -m1 -E '^ *(Protocol|Cipher) *:'
done

# Заголовки
curl -sS -D - -o /dev/null https://bshm.company/

# Пути и методы
for p in .git/config .env backup.zip admin login; do
  curl -sS -o /dev/null -w "$p %{http_code} %{size_download}\n" "https://bshm.company/$p"
done

# Автоматизированно (этот же набор, ~40 запросов)
python3 /root/site_prescan.py https://bshm.company --json-out /tmp/prescan.json
```

Файлы с выводом: `headers.txt`, `tls_legacy.txt`, `methods.txt`, `paths.txt`,
`nuclei3.txt`, `prescan.json` (каталог `/home/user/scan-bshm/`).
