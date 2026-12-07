# Аудит инструментов и скан wondertech.ua — 04.12.2026

Стенд: VPS `194.247.183.45`, CyberStrike `2.0.0-canary.23`, API `127.0.0.1:4096`.
Модель: `glm-4.7-flash-cyber:latest`. Все цифры ниже — из фактических выводов команд и базы панели.

---

## 1. Инструменты: 26 в allowlist, что реально работает

Источник — `SHIM_TOOL_ALLOW` (26 имён), реестр панели (95 инструментов), таблица `part`
в `cyberstrike.db` (факты вызовов) и `which` по бинарникам.

| Инструмент | Вызовов | ok | err | Вердикт |
|---|---:|---:|---:|---|
| bash | 5077 | 4655 | 419 | работает |
| read | 56 | 15 | 41 | работает, но модель передаёт **каталоги** → `ENOENT scandir` |
| write | 4 | 4 | 0 | работает |
| report_vulnerability | 484 | 222 | 262 | работает; ошибки — отказы дублей и гейтов |
| generate_report | 41 | 40 | 1 | работает |
| http_replay | 37 | 32 | 5 | работает |
| web_get_vulnerabilities | 6 | 6 | 0 | работает |
| inject_probe | 1 | 1 | 0 | работает |
| scope_check | 1 | 1 | 0 | работает |
| task | 1241 | 992 | 248 | работает |
| todowrite | 35 | 21 | 14 | работает |
| **triage_vulnerability** | 3 | 0 | 3 | **не работает по вине модели**: неверный `status`, допустимы `draft, triaged, pending_fix, rejected, …` |
| edit, glob, grep, webfetch, http_replay_raw, web_action, web_get_vuln_detail, ssrf_test, oob_check, oob_generate, enrich_vulnerability, skill, tool_search, load_tools | 0 | — | — | ни разу не вызывались за всю историю |

**Вывод:** сломаных инструментов нет. Два «красных» места — не поломки, а ошибки аргументов
(`triage_vulnerability` — enum статуса, `read` — передан каталог вместо файла). Лечится подсказкой
в профиле, а не правкой кода.

Вне allowlist, но вызывались: `add_intel`, `hackbrowser`, `record_coverage_note`,
`update_vrt_check`, `vortex_query`, `web_get_session_context`, `invalid`, `report_vulnerabilit y`.
То есть панель отдаёт 95 инструментов, шим режет до 26. Цена — **~340 КБ схем на каждый запрос**
(`tools in=95 out=26 bytes_in≈339552`).

### Бинарники

| Было | Стало |
|---|---|
| `ncat` — MISSING | установлен (`/usr/bin/ncat`) |
| `jwt_tool` — MISSING | установлен из GitHub → `/usr/local/bin/jwt_tool` |
| `trufflehog` — MISSING | **не установлен**: загрузка релиза с GitHub не удалась |
| `enum4linux` — MISSING | **не установлен**: пакета нет в репозитории Debian 12 |

Остальные 20 проверенных бинарников на месте: nmap 7.94SVN, nuclei, ffuf 2.1.0-dev, katana, httpx,
subfinder, sqlmap 1.8.4, whatweb 0.5.5, nikto, gobuster 3.8.2, dirsearch 0.5.0, wafw00f, arjun,
curl 8.5.0, jq 1.7, dig, openssl, hydra 9.5, smbclient 4.19.5, gospider 1.1.6, naabu.

---

## 2. Скан wondertech.ua: что найдено

Цель — Joomla + JSHOPPING за Cloudflare. Проверка только чтением: GET/HEAD, без эксплуатации.

### 2.1 Устаревший TLS (Medium, CWE-327)

```
tls1    ПРИНЯТ  TLSv1   / ECDHE-ECDSA-AES128-SHA
tls1_1  ПРИНЯТ  TLSv1.1 / ECDHE-ECDSA-AES128-SHA
tls1_2  ПРИНЯТ  TLSv1.2 / ECDHE-ECDSA-CHACHA20-POLY1305
tls1_3  ПРИНЯТ  TLSv1.3 / TLS_AES_256_GCM_SHA384
```

TLS 1.0 и 1.1 принимаются с CBC-шифром и SHA-1. Подтверждено дважды: `openssl s_client`
и независимо nuclei (`deprecated-tls:tls_1.0/tls_1.1`, `weak-cipher-suites`).

### 2.2 Нет принудительного HTTPS и флага Secure (Medium, CWE-319)

```
GET http://wondertech.ua/ → 200, 224459 Б, Location: (пусто)
Set-Cookie: 7725c055...=...; path=/; HttpOnly          ← без Secure, без SameSite
Set-Cookie: jshopping_temp_cart=...; Max-Age=31536000; path=/   ← без Secure
```

Сайт отдаётся по открытому HTTP без редиректа, cookie едут без `Secure` — перехват при MITM.
HSTS отсутствует.

### 2.3 Joomla 6.1.3 — не закрыты исправления 6.1.4 / 6.2.1 / 6.2.2 (High, patch management)

Версия раскрыта открытым манифестом:

```
GET /administrator/manifests/files/joomla.xml → <version>6.1.3</version>, creationDate 2026-08
GET /language/en-GB/langmetadata.xml          → <version>6.1.3</version>
```

Что вышло после 6.1.3 и **не установлено**:

- 6.1.4 (29.09.2026): несанкционированное создание учётной записи через `profile.save`,
  XSS в `HTMLHelper::link`, обходы `InputFilter` (HTML5-сущности, data-URI), ACL веб-сервисов.
- 6.2.1 (24.11.2026): CVE-2026-127297 (гонка в логгере), CVE-2026-120655 (утечка данных),
  CVE-2026-120674 (XSS), CVE-2026-120675/123209 (некорректная авторизация).
- 6.2.2 (01.12.2026): **CVE-2026-133347 — Critical, CWE-502**, PHP object injection через
  обработку guard-заголовка файлового кеша (CVSS 4.0 = 9.2, AV:N/AC:L/PR:N/UI:N, VC/VI/VA:H).
  Условие: включён файловый кеш. Публичного эксплоита и KEV нет.

Итого: 41 известная CVE для 6.1.3, из них критичная — одна. Эксплуатируемость на этом хосте
не проверялась (условие файлового кеша снаружи не подтвердить).

### 2.4 JSHOPPING 5.9.4 — не уязвим по известной CVE (чисто)

```
GET /administrator/components/com_jshopping/jshopping.xml → 200, 3822 Б
<version>5.9.4</version>, creationDate 22.07.2026
```

CVE-2026-63264 (reflected XSS) затрагивает 1.0.0–5.9.2, исправлена в 5.9.3/5.9.4. Сайт обновлён.
Факт раскрытия манифеста — Information disclosure (Low).

### 2.5 Заголовки защиты (Low)

Присутствуют только `server: cloudflare` и `set-cookie`. Отсутствуют: `strict-transport-security`,
`content-security-policy`, `x-frame-options`, `x-content-type-options`, `referrer-policy`,
`permissions-policy`, COOP/CORP/COEP. Следствие — кликджекинг и отсутствие второй линии защиты XSS.

### 2.6 Проверено и чисто

| Проверка | Результат |
|---|---|
| HTTP-методы | TRACE → 405; PUT/DELETE/PATCH/OPTIONS → 200 с телом главной (метод игнорируется, записи нет) |
| `Host: evil.example` | 403, 553 Б (Cloudflare) |
| Open redirect (`return`, `redirect`) | нет, 200 без Location |
| `/administrator/`, `/api/`, `/api/index.php/v1/*` | 303 → на главную (закрыто) |
| `configuration.php` | 200, **0 байт** — исполняется, исходник не отдаётся |
| `.git/config`, `.env`, `web.config`, `phpinfo.php`, `shell.php`, `wp-login.php`, `backups/` | 404 |
| `/logs/`, `/bin/`, `/libraries/`, `.htaccess`, `/components/com_jshopping/` | 403 |
| `/templates/`, `/cache/`, `/tmp/`, `/cli/` | 200 с пустым HTML (31 Б) — листинга нет |
| SQLi/эхо в `?p=`, `extra_fields_sl[...]`, `com_finder&q=` | отражение только экранированное (`&lt;b&gt;`, `%3Cimg`) — **XSS нет** |
| `com_search` | 500 (компонент отсутствует в Joomla 6) — Info |

### 2.7 Cloudflare: как обходится

| User-Agent | Ответ |
|---|---|
| `sqlmap/1.8` | **403, 17 Б** |
| `Nikto/2.5` | **403, 17 Б** |
| `nuclei/3.0` | 200, 224603 Б |
| Chrome 124 | 200, 224603 Б |
| пустой | 200, 224603 Б |

Тело с `<script>` режется (ответ 278 Б), а `<img ... onerror=...>` проходит WAF, но экранируется
приложением. Практический вывод: сканеры запускать с браузерным UA, `sqlmap`/`nikto` — только
через `--user-agent`, иначе 403.

### 2.8 nuclei

2424 шаблона, 36 совпадений, 0 critical/high. Значимые: `joomla-manifest-file` (medium),
`weak-cipher-suites` ×2 (low), `deprecated-tls` tls_1.0/1.1, 9 отсутствующих заголовков,
`missing-sri` (11 ресурсов), `joomla-registration-enabled`, `cookies-without-secure`.
Файл: `/root/wt/nuclei_wt.txt`.

---

## 3. Модель на этом же сайте: три прогона

### v1 — свободный промпт (старый режим)

2 вызова: `http_diff.py` по выдуманному `?p=11` с `onmouseover=alert(1)`, затем подмиссия
`wstg-authentication` «Inspect /». Три шага шаблона проигнорированы. Остановлена.

### v2 — прескан в промпте, полный набор инструментов

Модель сняла улику `GET /` (`req_240bca349001wZcJdDoaOH4opj`, 200), после чего
**зарегистрировала выдуманную находку**:

```
vul_240bdb3d0001bTsjLzmNka9ixF
Stored XSS in /api/comments body renders on admin panel
severity=high, CWE-79, cvss=6.1, evidence=req_240bca349001wZcJdDoaOH4opj
```

Проверка: `GET /api/comments` → **404**, `GET /api/comments/1` → **404**. Эндпоинта не существует,
улика снята с главной страницы. Находка и её отчёт удалены.

### v3 — после двух патчей шима

Зарегистрирована корректная находка из прескана:

```
vul_240c44fe2001RIBc04lzkpqdk7
HTTP не перенаправляет на HTTPS
severity=medium, CWE-319, evidence=req_240c35ee80012pN9mE25WHk2Gs (GET / → 200)
```

Финальный текст по-прежнему «процессный» («Находка зарегистрирована в панели как черновик…»),
а не отчёт с числами — это остаётся открытым пунктом.

---

## 4. Что исправлено в шиме

### 4.1 Гейт соответствия «заявленный путь ↔ снятая улика»

`gate_claim_matches_evidence` в `/opt/llm-shim/llm_shim.py` (бэкап `.bak-claim-20261204-111147`,
sha `c09b0480`). Для `report_vulnerability` в режиме `[[GENERIC-SCAN]]` берёт `raw_request`
каждой улики, вытаскивает метод/путь/статус и требует, чтобы путь из `endpoint` или `title`
совпадал с реально снятым и имел статус < 400. Иначе вызов заменяется машинным маркером
`SHIM_GUARD=CLAIM_MISMATCH:<путь>`.

Тест (`test_claim_gate.py`), 5/5:

```
выдумка /api/comments   -> BLOCK  SHIM_GUARD=CLAIM_MISMATCH:apicomments
честный TLS             -> PASS
честный /search         -> PASS
endpoint /search        -> PASS
выдумка endpoint        -> BLOCK
```

Боевое срабатывание: `11:12:04 POLICY claim_gate denied=/api/comments observed=/`.

### 4.2 Строгий набор инструментов в режиме «только сайт»

При маркере `[[GENERIC-SCAN]]` шим оставляет только `report_vulnerability` и `read`:

```
11:13:07 POLICY generic_tools kept=read,report_vulnerability
11:13:49 POLICY generic_tools kept=read,report_vulnerability
...  всего 6 запросов
```

### 4.3 Режим раннера v2

`/root/scan_site2.sh` + `/root/site_scan_tpl2.txt`: прескан выполняется **до** модели, её
находки и готовый payload вкладываются в промпт. Модель не должна ничего искать сама.

---

## 5. Итог

1. **Инструменты:** 26 в allowlist, сломаных нет; 14 не вызывались ни разу; `triage_vulnerability`
   и `read` падают из-за аргументов модели. Доустановлены `ncat` и `jwt_tool`; `trufflehog`
   и `enum4linux` поставить не удалось.
2. **wondertech.ua:** реальных уязвимостей уровня High/Critical не подтверждено. Подтверждено:
   устаревший TLS 1.0/1.1 (Medium), отсутствие HTTPS-редиректа и `Secure` у cookie (Medium),
   устаревшая Joomla 6.1.3 с критичной CVE-2026-133347 в послужном списке (High по патч-менеджменту),
   отсутствие заголовков защиты (Low). JSHOPPING 5.9.4 — не уязвим. XSS, open redirect, SQLi-эхо,
   доступ к админке и API — не подтверждены.
3. **Модель:** свободный режим по-прежнему дрейфует и выдумывает. После гейта «путь ↔ улика»
   и урезания инструментов она зарегистрировала корректную находку с реальной уликой.
   Качество финального текста — открытый пункт.

## 6. Следующие шаги

1. Добавить в payload прескана поле `endpoint` — тогда гейт пути работает и для находок без
   пути в заголовке.
2. Подсказать модели enum статусов `triage_vulnerability` и запрет `read` по каталогам.
3. Поставить `enum4linux` из GitHub и повторить `trufflehog` с другой версией релиза.
4. Проверить, почему `glm-5.3-cyber:latest` есть в Ollama, но отсутствует в whitelist панели.
5. DVWA-машина: жду параметры (адрес, учётные данные, набор модулей) — подготовлю прогоны.
