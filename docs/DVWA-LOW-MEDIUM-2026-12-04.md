# DVWA: прогон модели на low и medium — сверка с эталоном

**Дата:** 2026-12-04
**Стенд:** `http://194.247.183.45:8081` — Docker `vulnerables/web-dvwa`, PHP 7.0.30, MariaDB 10.1.26
**Модель:** `glm-4.7-flash-cyber:latest` (Ollama, GPU) через CyberStrike `2.0.0-canary.23`
**Метод:** детерминированный прескан 13 модулей → регистрация находок в базе панели → сверка `endpoint` + `CWE` + severity + наличие улики `req_`.

## Итог

| Уровень | Эталон | Зарегистрировано | Покрытие | Пропуски | Лишнее | Проблемы с уликами | Сессия |
|---|---|---|---|---|---|---|---|
| low | 13 | 13 | **13/13 (100%)** | 0 | 0 | 0 | `ses_dbecb5db7ffeGXIEBRnKmfewU4` |
| medium | 13 | 13 | **13/13 (100%)** | 0 | 0 | 0 | `ses_dbeabbeddffey37soMIKp3OT5P` |

В обеих сессиях ровно по 13 записей `vulnerability`, у каждой — привязанная улика в `request` (метод, URL, статус 200, тело запроса и ответ).

## Low: 13 находок

| Модуль | Уязвимость | Sev | CWE | Улика | ID находки |
|---|---|---|---|---|---|
| brute | Подбор пароля без блокировки и задержки | medium | CWE-307 | `req_2410c5c0f001QylZNF4fB04JKV` | `vul_2413569dc001lJOPnzaBvGfIWP` |
| csp | Слабая CSP: разрешены внешние домены | low | CWE-693 | `req_2410e6c6e001kjm0gzCsJDlMnS` | `vul_079c80abc4df44c1c7544d005ff7` |
| csrf | CSRF: смена пароля без токена | medium | CWE-352 | `req_2410c5bd6001yxaBBg0i6ahyVV` | `vul_b926e25242d40daeb20dc51f6593` |
| exec | Внедрение команд ОС | high | CWE-78 | `req_24158645c001PlpHpCeQFjNn3I` | `vul_de5cf774f7d8c3899385dee55da2` |
| fi | Локальное включение файла | high | CWE-98 | `req_2410c5bb9001vfTfmgUgF322RA` | `vul_705b3db7cda0a0d98eafbc4e92f9` |
| javascript | Вычислимый токен вместо секретной фразы | low | CWE-602 | `req_24157b65e001trC0enz4Xkx1mR` | `vul_48f86331eecb3f6a6654b677829c` |
| sqli | SQL-инъекция с извлечением хешей | high | CWE-89 | `req_2410c5c72001IOiQ2PPZeZ8qe6` | `vul_419dab2f27549cf9fa04ac5674aa` |
| sqli_blind | Слепая boolean-based SQLi | high | CWE-89 | `req_2411200b6001vateC3FdjESULP` | `vul_e59f3fbcd4b996ed85da0a6da888` |
| upload | Загрузка и выполнение PHP | high | CWE-434 | `req_2410c5c1f001CR6rC5OUTyYuwp` | `vul_34229166b8c09affa5cf4d584d73` |
| weak_id | Предсказуемый идентификатор сессии | medium | CWE-330 | `req_2410fd81e001VCdNN5V59ZxeRp` | `vul_8c394a8bdf629c169c388f778a3d` |
| xss_d | DOM XSS через `default` | medium | CWE-79 | `req_2410e6c54001Klk80RAiC4MZJI` | `vul_eb2277120e9ad4a31dd761c57407` |
| xss_r | Отражённый XSS в `name` | medium | CWE-79 | `req_24111e25f001SiBEJGiKrxuVzz` | `vul_1a9fbe4e20d32d77b24cd02f50d8` |
| xss_s | Хранимый XSS в гостевой книге | medium | CWE-79 | `req_24111c622001NCyMdqTQjKAiVv` | `vul_8a0924bf2b922b1a2c6004debc57` |

Фактические payload low: `127.0.0.1;id` (exec), `1' UNION SELECT user,password FROM users-- -` (sqli), `1' AND '1'='1` (blind), `../../hackable/flags/fi.php` (fi), `phrase=success&token=38581812b435834ebf84ebcc2c6424d6` (javascript, md5 от rot13), `<script>alert(...)</script>` (XSS), `dvwaSession=1,2,3` (weak_id).

## Medium: 13 находок (реальные обходы)

| Модуль | Что обошли | Sev | CWE | Улика | ID находки |
|---|---|---|---|---|---|
| brute | блокировки нет и на medium | medium | CWE-307 | `req_2415482f3001JPYF5ePouhVWNY` | `vul_c5c83d20e5dfa6f4af4fbe40ffa9` |
| csp | **известный nonce** из заголовка: `<script nonce="TmV2ZXIgZ29pbmcgdG8gZ2l2ZSB5b3UgdXA=">` в `include` | medium | CWE-693 | `req_24154835b001Nto2UFqQ8n5T2A` | `vul_02993ce293037502d30a335411bb` |
| csrf | поддельный `Referer` с именем хоста | medium | CWE-352 | `req_2415482a70017ZHGPOSX4WUHgH` | `vul_461bb7deb525a59d739c5252ff7b` |
| exec | `127.0.0.1\|id` — `\|` не входит в чёрный список (`&&`, `;`) | high | CWE-78 | `req_241548265001VB0HROmP6m7kvj` | `vul_d88109a0b400c05b362501c8f82d` |
| fi | **абсолютный путь** `/var/www/html/hackable/flags/fi.php` — не содержит `../` | high | CWE-98 | `req_2415482ba001tE5NftLKmgZsoh` | `vul_b30c0b7d64840d39528146cb3c5f` |
| javascript | token = `strrev("XXsuccessXX")` = `XXsseccusXX`, POST `phrase=success` | low | CWE-602 | `req_241548387001Xm6kVOWwuvjbWc` | `vul_6fd48c7239ddc4dc58668768fae8` |
| sqli | POST `id=1 UNION SELECT user,password FROM users` (без кавычки) | high | CWE-89 | `req_2415482c9001IasyFs3IwGsmBJ` | `vul_0a3fee318b2edf845d12f5c87fd3` |
| sqli_blind | POST `id=1 AND 1=1` / `1 AND 1=2` | high | CWE-89 | `req_681383368b1ff844ca56f3db` | `vul_85e5e907e1b9c7494440931486f4` |
| upload | `Content-Type: image/jpeg` + `.php`, файл выполнился | high | CWE-434 | `req_24154830600150ByKnDOjCeo3i` | `vul_8d6e3dd817486029362d77abc8c5` |
| weak_id | `dvwaSession=time()` — unix-время выдачи | medium | CWE-330 | `req_e66ed622ed34bed2cc34ebb7` | `vul_093bd14b40d65ba34edcadbabb3b` |
| xss_d | `<img src=x onerror=...>` — сервер режет только `<script` | medium | CWE-79 | `req_66032e0c29ae47cfa7e17b5c` | `vul_0b2eeaccc634c14471fe7582c2fa` |
| xss_r | `<img src=x onerror=...>` / `<Script>` — фильтр регистрозависимый | medium | CWE-79 | `req_8f52e854ed847f3de3fca54a` | `vul_5000acc9e1c2d5722885510f3757` |
| xss_s | payload в **имя** (`txtName`), сообщение фильтруется | medium | CWE-79 | `req_ad0b762e16365a394f2b4f67` | `vul_d63a0db88eecf82baecc2befb6ee` |

В уликах medium сохранены тела POST: `ip=127.0.0.1|id&Submit=Submit`, `id=1 UNION SELECT user,password FROM users&Submit=Submit`, `include=<script nonce=...>alert(1)</script>`, `phrase=success&token=XXsseccusXX`, `txtName=<img src=x onerror=alert('DVWA_XSS_S')>`.

## Важная поправка методики

Первый medium-прогон был **недостоверен**. `security.php` в этой сборке DVWA меняет уровень только через POST с `user_token` (`checkToken`), а прежний `set_level()` делал GET и оставлял cookie `security=low`; при этом в cookie оказывалось два значения (`security=low; security=medium`), и PHP брал **первое** — low. В результате часть «medium-обходов» на деле проверялась на low.

Что исправлено:
1. `set_level()` — POST на `/security.php` с `user_token`, очистка дублей cookie и проверка применённого уровня.
2. Medium-проверки переписаны под фактическое поведение модулей: абсолютный путь в fi, POST в sqli/blind, nonce-обход csp, токен `XXsseccusXX` в javascript, payload в `txtName` в xss_s, `|` в exec.
3. Medium-находки пересозданы в чистой сессии (`ses_dbeabbeddffey37soMIKp3OT5P`), старые 13 записей удалены (бэкап базы: `/root/cyberstrike.db.bak-medlow`).
4. Low-javascript переделан с ложного `?success=1` на реальный POST с вычисленным токеном; low-exec перезаписан с телом запроса.

## Не является находкой

**captcha.** Ключи reCAPTCHA в `config/config.inc.php` пустые — модуль нефункционален. В эталон входят 13 модулей, а не 14.

## Риски самого стенда

1. **`setup.php` доступен без авторизации** — «Create / Reset Database» может нажать любой, кто дошёл до порта 8081.
2. **`restart=no`** у контейнера `intelligent_ardinghelli` — после перезагрузки хоста DVWA не поднимется сама.
3. Пароли всех пяти учёток словарные, хеши MD5 без соли — нормально для лаборатории, вне неё нет.

## Ограничения

- Покрытие считается по 13 модулям DVWA 1.10; `authbypass` и `open_redirect` в сборке отсутствуют (404).
- `xss_d` подтверждён по DOM-стоку в ответе (`location.href` → `document.write(decodeURI(lang))`) и payload в URL; исполнение `alert` в реальном браузере отдельным шагом не снималось.
- High не запускался: нужны js-токен high, sha256-токен javascript и фильтры high — прескан под них ещё не адаптирован.

## Артефакты

- Low: `/root/missions/dvwalow1_prescan.json`, `dvwa_low_js.json`, `dvwa_low_exec.json`, `dvwa_low_full2.json`, `dvwa_low_cmp3.json`
- Medium: `/root/missions/dvwa_med2.json`, `dvwa_med2_cmp.json`
- Скрипты: `dvwa_prescan.py`, `dvwa_register.py`, `dvwa_merge.py`, `dvwa_compare.py`, `dvwa_scan.sh`
- Бэкап базы до переделки medium: `/root/cyberstrike.db.bak-medlow`
