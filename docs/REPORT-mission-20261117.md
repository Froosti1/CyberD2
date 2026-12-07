# Миссия wondertech.ua — 2026-11-17

## Итог

- DAST Acunetix запущен в рамках миссии: `scan_id = 7209c16a-794b-4f25-8f5f-4f189127252a`, профиль «Cross-site Scripting Vulnerabilities» (`11111111-1111-1111-1111-111111111116`), старт `2026-11-17T09:10:27Z`, статус на 16:25 MSK — **completed** (скан шёл ~7 часов: сайт за Cloudflare).
- Результат: **506 находок severity high**, остальных уровней нет. Все находки — `Cross site scripting`; это **100 уникальных URL** и **447 уникальных пар «URL + параметр/деталь»** (Acunetix пишет отдельную запись на каждый инстанс параметра).
- Выгрузка результатов: `acunetix/findings-7209c16a-794b-4f25-8f5f-4f189127252a.json` и `.md` (импорт выполнен инструментом `acunetix_import`, 506 записей).
- PDF-отчёт по завершённому скану: `acunetix/report-7209c16a-794b-4f25-8f5f-4f189127252a.pdf`, **1 556 153 байта**, `report_id = a80fcfb0-2f8a-4cea-86fc-a749c90e1c37`, шаблон `11111111-1111-1111-1111-111111111111`.

## Повторная проверка подтверждённой находки (reflected XSS, фильтр цены)

Запрос: `/cables?extra_fields_sl[export_43][min]=11/2011%22onmouseover%3Ddocument.body.dataset.pwned%3D1%20x%3D%22`

- baseline: HTTP 200, 218 783 Б (`evidence/mission-baseline.html`), вхождений payload — 0;
- exploit: HTTP 200, 219 620 Б (`evidence/mission-exploit.html`), вхождений payload — 9;
- sink: `input#ch_slider_from_export_43`, атрибут `value` разорван:
  `value="11/2011"onmouseover=document.body.dataset.pwned=1 x=""`;
  в baseline на том же месте `value=""`.
- Исполнение в браузере подтверждено доверенным событием mouseover (`evidence/cables-xss-executed.png`); эксплуатация требует действия пользователя (UI:R).

Статус: **воспроизводится без изменений** (проверка 2026-11-17, 13:18–13:19 MSK, повторно после завершения скана не менялась).

## Сравнение с прошлым прогоном (scan c3404c20-2a80-4929-8a86-ea37d14f2ba4, профиль Full Scan)

| Параметр | Прошлый прогон | Новый прогон |
|---|---|---|
| Профиль | Full Scan | Cross-site Scripting |
| Severity counts | 397 high, 762 medium, 84 low, 14 info | **506 high**, 0 medium/low/info |
| Импортировано записей | 98 XSS | **506** |
| Уникальных URL | — | **100** |
| Уникальных пар URL+параметр | — | **447** |
| Опровергнуто вручную | 31 URI-находка (sink hidden, `<`/`>` режет Cloudflare) | выборка не проверялась построчно; проверены 3 находки + price-filter |
| Price-filter XSS | подтверждён | подтверждён повторно |

Новых классов уязвимостей новый прогон не дал: всё, что Acunetix отдаёт по XSS-профилю, — тот же класс reflected XSS, что и в прошлый раз; выросло только количество инстансов (506 против 397).

## Проверка панели CyberStrike

- `systemctl is-active cyberstrike` → `active`; `GET /global/health` → `{"healthy":true,"version":"2.0.0-canary.23"}`.
- `index.html` ссылается на `assets/index-x50gLlH2.js`, ассет отдаётся 200; в нём присутствует исправление `I()?.review?.mode?.()`.
- Headless Chrome 131: главная отрисована (37 кнопок, список проектов), клик «New session» открывает `/new-session?draftId=<uuid>`, появляется поле ввода, `JS-исключений: 0`, баннеров «Settings context…» и «Something went wrong» нет (скриншот `evidence/panel-new-session-20261117.png`).
- bash-инструмент агента в сессии с рабочим каталогом `/root/engagements/wondertech.ua` вернул `BASH_OK`, `pwd` и листинг каталога (ранее в этом месте был `ENOENT: posix_spawn '/usr/bin/bash'`).
- Важно: встроенный в Acunetix Chromium 74 не выполняет современный бандл (optional chaining, `SyntaxError: Unexpected token .`), поэтому панель им проверять нельзя — валидные результаты даёт только актуальный браузер.

## Что сломалось в ходе миссии и было исправлено

1. **Acunetix API-сессия.** Каждый вызов MCP-инструмента логинился заново с `logout_previous: true`, из-за чего после ~7 опросов статуса приходил 401. Исправлено: общий файл токена `/root/.ax.token`, кэш в процессе, автоматический повторный логин при 401.
2. **acunetix_vulns / acunetix_import.** Серверный фильтр `scan_id` Acunetix игнорирует, а курсорная пагинация читалась не из того поля (`pagination.cursors[1]`) — импорт возвращал 0 находок. Исправлено: обход всех страниц + фильтрация по `target_id` скана; проверено на живом скане (506 записей).
3. **bash-инструмент агента.** В сессии с несуществующим рабочим каталогом падал `ENOENT: posix_spawn '/usr/bin/bash'`. Причина — отсутствующий cwd сессии; каталоги `/root/patch`, `/root/p3`, `/root/schema-test` восстановлены, в той же сессии bash после этого работал.
4. **Панель.** Исправлен бандл (`reading 'review'`, `Settings context must be used within a context provider`): проверка новой сессии в Chrome 131 проходит без ошибок.

## Ограничения

- Счётчик `progress` у скана всегда 0 (404 на `/status/v1/<session>/wvs`), поэтому ETA не отображался; фактическое завершение — 16:25 MSK.
- Модель миссии (`qwen-cyber-27b:latest`) ушла в циклы: 63 вызова bash вместо лимита 12, повторные «раунды» проверки, шаги `exploit_save` и `report_vulnerability` не выполнены; верификация, импорт, PDF и этот отчёт выполнены оператором через те же инструменты.
- Cloudflare блокирует часть TLS-отпечатков curl_cffi: `chrome124`/`chrome120` получают SSL reset, рабочий профиль — `safari17_0`.
- Построчная перепроверка всех 506 находок не проводилась: проверены 3 находки из импорта и ранее подтверждённый price-filter XSS; остальные остаются «требуют проверки» (Acunetix, confidence 90–100).
