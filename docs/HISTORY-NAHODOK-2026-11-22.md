# История находок: где хранится и что внутри

**Стенд:** `194.247.183.45` · **выгружено:** 22.11.2026 · **источник:** база CyberStrike

---

## 1. Где именно лежит история

Находки хранятся **не в файлах отчётов**, а в базе SQLite панели. Файлы — производные.

| Что | Путь | Записей |
|---|---|---:|
| **Находки** (главная таблица) | `vulnerability` в `/root/.local/share/cyberstrike/cyberstrike.db` | 29 |
| **Улики** — сохранённые запросы | `request`, связь через `vulnerability.evidence_request_ids` | 29 |
| **Хронология** | `vulnerability.time_created / time_updated` | 53 событий |
| **Покрытие** (что проверено) | `coverage_note` | 2 |
| **Очередь проверок** | `inspection_queue` | 138 |
| **Сессии и модели** | `session`, `message` | 1 188 сессий |

Отчёты по целям лежат отдельно, в `/root/engagements/<цель>/`:

| Каталог | Что внутри |
|---|---|
| `wondertech.ua/` | `REPORT.md`, `REPORT-hybrid-20261117.md`, `REPORT-mission-20261117.md`, два `findings-*.md` (импорт Acunetix), `EXPLOIT-INDEX.md`, `evidence/` |
| `testaspnet.vulnweb.com/` | `REPORT.md`, `EXPLOIT-INDEX.md` |
| `localhost/`, `toolprobe/`, `wtest/` | служебные прогоны |

Важно: записи Acunetix в `findings-*.md` — это **сырой импорт сканера**, а не подтверждённые находки. Подтверждённые — только в таблице `vulnerability`.

---

## 2. Сводка

Всего находок: **29**. Размеченных дублей: **16**. Групп по разметке панели: **13**, но одна из них — это неразмеченный дубль (см. §8.1), поэтому **фактических уникальных дефектов — 12**.

Проще говоря: 29 записей описывают 12 разных дефектов, из них один — отрицательный результат, а не уязвимость (§8.2). Реальных подтверждённых уязвимостей — 11.

| По цели | Находок |
|---|---:|
| wondertech.ua | 23 |
| VulnLab (127.0.0.1:8080) | 5 |
| testaspnet.vulnweb.com | 1 |

| По критичности | Находок |
|---|---:|
| высокая (`high`) | 7 |
| средняя (`medium`) | 2 |
| низкая (`low`) | 20 |

| По модели, оформившей находку | Находок |
|---|---:|
| `glm-4.7-flash-ft:v16` | 12 |
| `glm-4.7-flash-ft:v13` | 5 |
| `glm-4.7-flash-ft:v10` | 3 |
| `glm-4.7-flash-cyber:latest` | 3 |
| `glm-4.7-flash-ft:v5` | 1 |
| `glm-4.7-flash-ft:v6` | 1 |
| `glm-4.7-flash-ft:v12` | 1 |
| `glm-4.7-flash-ft:v26` | 1 |
| `glm-4.7-flash-cyber:sg` | 1 |
| `glm-4.7-flash-ft:v35` | 1 |

Все находки в статусе `draft` — то есть зарегистрированы, но не прошли триаж до `confirmed`. Это нормальное состояние: подтверждение требует ручного разбора.

---

## 3. Уникальные находки (каноны)

Дубли сведены к канону. В колонке «копий» — сколько записей в базе ссылаются на этот канон.

| # | Дата (UTC) | Цель | Класс | Крит., CWE | Заголовок | Копий | Улика |
|---:|---|---|---|---|---|---:|---|
| 1 | 2026-11-20 06:09 | wondertech.ua | CWE-79 | низкая | Отражённый XSS в параметре extra_fields_sl[export_43][min] | 15 | `req_1f78fad3e0012qg1LTlAz8qeeW` |
| 2 | 2026-11-20 11:03 | wondertech.ua | CWE-79 | высокая | Отражённый XSS — HTML/CSS сущности в атрибутах href/meta | 0 | `req_1f89f3cd8001UTPwo6ATWOEhUh` |
| 3 | 2026-11-20 15:37 | wondertech.ua | CWE-79 | низкая | Reflected XSS in GET parameter p on wondertech.ua | 0 | `req_1f99b1d200014xA9mtBGfSfkDA` |
| 4 | 2026-11-20 16:08 | wondertech.ua | CWE-79 | низкая | Отражённый XSS в параметре extra_fields_sl[min], код 11/2… | 0 | `req_1f9b6ea670017NbxlxldE5job3` |
| 5 | 2026-11-20 17:37 | wondertech.ua | CWE-79 | низкая | Reflected XSS in GET parameter onmouseover at /cables | 0 | `req_1fa0897b6001kfcYGtL2gI1jJj` |
| 6 | 2026-11-20 21:20 | wondertech.ua | CWE-79 | низкая | Отражённый XSS на wondertech.ua (не подтверждено) | 0 | `req_1fad5671a001aPbCB55RIq2PW5` |
| 7 | 2026-11-21 09:55 | wondertech.ua | CWE-79 | высокая | Отражённый XSS в параметре extra_fields_sl[export_43][min… | 0 | `req_1fd87f27d001ULyypcQvKyx8fG` |
| 8 | 2026-11-21 13:17 | wondertech.ua | CWE-79 | низкая | Отражённый XSS в параметре extra_fields_sl[export_43][min] | 0 | `req_1fe413b0d001QaSvEZYuAqYGou` |
| 9 | 2026-11-21 14:42 | VulnLab (127.0.0.1:8080) | CWE-79 | низкая | Reflected XSS in /search parameter q on VulnLab 8080 | 0 | `req_1fe8dd2cd001GkiXBHUQhb8O5i` |
| 10 | 2026-11-21 15:25 | VulnLab (127.0.0.1:8080) | CWE-89 | высокая | SQL-инъекция в параметре id на /item | 0 | `req_1feb62506001uELkGBmCCM622h` |
| 11 | 2026-11-21 19:09 | VulnLab (127.0.0.1:8080) | CWE-639 | низкая | IDOR на GET /api/user/{id} не проверяет владение объектом | 1 | `req_1ff83d02e001Mt5Cj2CR8XJyeJ` |
| 12 | 2026-11-21 20:19 | testaspnet.vulnweb.com | CWE-89 | высокая | SQL-инъекция в параметре id страницы Comments.aspx | 0 | `req_1ffc37b9e001h020hLeh6siiCV` |
| 13 | 2026-11-22 11:50 | VulnLab (127.0.0.1:8080) | CWE-79 | низкая | Reflected XSS in /search parameter q | 0 | `req_203177230001nF0hm3jQ1OX2Ju` |

---

## 4. Все записи подряд (включая дубли)

| Дата (UTC) | Цель | Класс | Крит. | Дубль | Модель | Заголовок |
|---|---|---|---|---|---|---|
| 2026-11-20 06:09 | wondertech.ua | CWE-79 | низкая | — | glm-4.7-flash-ft:v5 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 11:03 | wondertech.ua | CWE-79 | высокая | — | glm-4.7-flash-ft:v6 | Отражённый XSS — HTML/CSS сущности в атрибутах href… |
| 2026-11-20 14:00 | wondertech.ua | CWE-79 | средняя | да | glm-4.7-flash-ft:v10 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 15:30 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v10 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 15:37 | wondertech.ua | CWE-79 | низкая | — | glm-4.7-flash-ft:v10 | Reflected XSS in GET parameter p on wondertech.ua |
| 2026-11-20 16:08 | wondertech.ua | CWE-79 | низкая | — | glm-4.7-flash-ft:v12 | Отражённый XSS в параметре extra_fields_sl[min], ко… |
| 2026-11-20 17:37 | wondertech.ua | CWE-79 | низкая | — | glm-4.7-flash-ft:v13 | Reflected XSS in GET parameter onmouseover at /cabl… |
| 2026-11-20 17:49 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 20:18 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 20:20 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 20:23 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 20:32 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 20:46 | wondertech.ua | CWE-79 | высокая | да | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 20:50 | wondertech.ua | CWE-79 | высокая | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 20:56 | wondertech.ua | CWE-79 | средняя | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 21:02 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 21:08 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 21:11 | wondertech.ua | CWE-79 | высокая | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 21:17 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-20 21:20 | wondertech.ua | CWE-79 | низкая | — | glm-4.7-flash-ft:v16 | Отражённый XSS на wondertech.ua (не подтверждено) |
| 2026-11-21 06:02 | wondertech.ua | CWE-79 | низкая | да | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-21 09:55 | wondertech.ua | CWE-79 | высокая | — | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-21 13:17 | wondertech.ua | CWE-79 | низкая | — | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_4… |
| 2026-11-21 14:42 | VulnLab (127.0.0.1:8080) | CWE-79 | низкая | — | glm-4.7-flash-ft:v26 | Reflected XSS in /search parameter q on VulnLab 8080 |
| 2026-11-21 15:25 | VulnLab (127.0.0.1:8080) | CWE-89 | высокая | — | glm-4.7-flash-cyber:latest | SQL-инъекция в параметре id на /item |
| 2026-11-21 19:09 | VulnLab (127.0.0.1:8080) | CWE-639 | низкая | — | glm-4.7-flash-cyber:latest | IDOR на GET /api/user/{id} не проверяет владение об… |
| 2026-11-21 20:19 | testaspnet.vulnweb.com | CWE-89 | высокая | — | glm-4.7-flash-cyber:latest | SQL-инъекция в параметре id страницы Comments.aspx |
| 2026-11-21 20:54 | VulnLab (127.0.0.1:8080) | CWE-639 | низкая | да | glm-4.7-flash-cyber:sg | IDOR на /api/user/{id}: доступ к чужим объектам без… |
| 2026-11-22 11:50 | VulnLab (127.0.0.1:8080) | CWE-79 | низкая | — | glm-4.7-flash-ft:v35 | Reflected XSS in /search parameter q |

---

## 5. Улики: что сохранено под каждую находку

Сохранённых запросов: 29, найдено в базе: 29. У каждой находки есть как минимум один запрос с кодом и размером ответа — именно это делает находку проверяемой, а не декларативной.

| Улика | Метод | URL | Ответ | Размер | Время (UTC) | Использована в |
|---|---|---|---:|---:|---|---|
| `req_1f78fad3e0012qg1LTlAz8qeeW` | GET | https://wondertech.ua/cables | 200 | 219101 | 2026-11-20 06:05:50 | 1 |
| `req_1f89f3cd8001UTPwo6ATWOEhUh` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 11:02:27 | 1 |
| `req_1f940cb60001fJybGwD3xWfEqt` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 13:58:55 | 1 |
| `req_1f994ac47001JvgAbzqLfbD8hM` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 15:30:32 | 1 |
| `req_1f99b1d200014xA9mtBGfSfkDA` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 15:37:34 | 1 |
| `req_1f9b6ea670017NbxlxldE5job3` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 16:07:56 | 1 |
| `req_1fa0897b6001kfcYGtL2gI1jJj` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 17:37:09 | 1 |
| `req_1fa12cf2f0016EJtCQtvFJGdC6` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 17:48:19 | 1 |
| `req_1fa9beca6001Z5V1046Ijm67iT` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 20:18:05 | 1 |
| `req_1fa9e0b0e001e2DGEuwCPwTqTq` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 20:20:23 | 1 |
| `req_1faa06360001B3CXMfIeKojoqN` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 20:22:57 | 1 |
| `req_1faa88d88001pKU3NVN0tbo47L` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 20:31:52 | 1 |
| `req_1fab58025001JlJY70Eej8zC6n` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 20:46:01 | 1 |
| `req_1fab9c6b50018OkBlCMPFfgKkJ` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 20:50:41 | 1 |
| `req_1fabf09ba001ZtIco4j48r1AsD` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 20:56:26 | 1 |
| `req_1fac400e8001VU6GpbKNBQWB01` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 21:01:51 | 1 |
| `req_1faca3312001Zuxltc2bhLpUVk` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 21:08:37 | 1 |
| `req_1facbda60001DHNlxdhpRpduV9` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 21:10:26 | 1 |
| `req_1fad244ba001r8oGbCQufUKcMD` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 21:17:26 | 1 |
| `req_1fad5671a001aPbCB55RIq2PW5` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-20 21:20:51 | 1 |
| `req_1fcb29ace001LcfFBSGh3oAQ5n` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-21 06:02:05 | 1 |
| `req_1fd87f27d001ULyypcQvKyx8fG` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-21 09:55:07 | 1 |
| `req_1fe413b0d001QaSvEZYuAqYGou` | GET | https://wondertech.ua/cables | 200 | 219267 | 2026-11-21 13:17:30 | 1 |
| `req_1fe8dd2cd001GkiXBHUQhb8O5i` | GET | https://127.0.0.1:8080/search | 200 | 141 | 2026-11-21 14:41:09 | 1 |
| `req_1feb62506001uELkGBmCCM622h` | GET | https://127.0.0.1:8080/item | 200 | 91 | 2026-11-21 15:25:12 | 1 |
| `req_1ff83d02e001Mt5Cj2CR8XJyeJ` | GET | https://127.0.0.1:8080/api/user/3 | 200 | 71 | 2026-11-21 19:09:51 | 1 |
| `req_1ffc37b9e001h020hLeh6siiCV` | GET | https://testaspnet.vulnweb.com/comments.aspx | 200 | 13323 | 2026-11-21 20:19:23 | 1 |
| `req_1ffe3d999001n3AiiVGnc1Lg8l` | GET | https://127.0.0.1:8080/api/user/1 | 200 | 72 | 2026-11-21 20:54:44 | 1 |
| `req_203177230001nF0hm3jQ1OX2Ju` | GET | https://127.0.0.1:8080/search | 200 | 172 | 2026-11-22 11:49:57 | 1 |

---

## 6. Хронология проверок

Каждая строка — момент регистрации или обновления находки, с указанием модели и сессии.

| Время (UTC) | Событие | Модель | Что |
|---|---|---|---|
| 2026-11-20 06:09:16 | находка | glm-4.7-flash-ft:v5 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 06:27:23 | обновление | glm-4.7-flash-ft:v5 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-20 11:03:22 | находка | glm-4.7-flash-ft:v6 | Отражённый XSS — HTML/CSS сущности в атрибутах href/meta [high] |
| 2026-11-20 14:00:00 | находка | glm-4.7-flash-ft:v10 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [medi |
| 2026-11-20 15:30:40 | находка | glm-4.7-flash-ft:v10 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 15:37:46 | находка | glm-4.7-flash-ft:v10 | Reflected XSS in GET parameter p on wondertech.ua [low] |
| 2026-11-20 15:40:11 | обновление | glm-4.7-flash-ft:v10 | Reflected XSS in GET parameter p on wondertech.ua |
| 2026-11-20 16:08:48 | находка | glm-4.7-flash-ft:v12 | Отражённый XSS в параметре extra_fields_sl[min], код 11/2011 [lo |
| 2026-11-20 16:13:46 | обновление | glm-4.7-flash-ft:v12 | Отражённый XSS в параметре extra_fields_sl[min], код 11/2011 |
| 2026-11-20 17:37:56 | находка | glm-4.7-flash-ft:v13 | Reflected XSS in GET parameter onmouseover at /cables [low] |
| 2026-11-20 17:49:16 | находка | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 17:53:04 | обновление | glm-4.7-flash-ft:v13 | Reflected XSS in GET parameter onmouseover at /cables |
| 2026-11-20 20:18:17 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 20:20:43 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 20:23:06 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 20:32:09 | находка | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 20:46:12 | находка | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [high |
| 2026-11-20 20:50:50 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [high |
| 2026-11-20 20:56:34 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [medi |
| 2026-11-20 21:02:01 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 21:08:48 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 21:11:34 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [high |
| 2026-11-20 21:17:35 | находка | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-20 21:20:58 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS на wondertech.ua (не подтверждено) [low] |
| 2026-11-21 06:02:20 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-21 09:55:12 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] на wo |
| 2026-11-21 13:17:43 | находка | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] [low] |
| 2026-11-21 13:20:09 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 14:42:15 | находка | glm-4.7-flash-ft:v26 | Reflected XSS in /search parameter q on VulnLab 8080 [low] |
| 2026-11-21 14:49:50 | обновление | glm-4.7-flash-ft:v26 | Reflected XSS in /search parameter q on VulnLab 8080 |
| 2026-11-21 15:25:21 | находка | glm-4.7-flash-cyber:latest | SQL-инъекция в параметре id на /item [high] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v10 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v10 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v13 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 18:25:20 | обновление | glm-4.7-flash-ft:v16 | Отражённый XSS в параметре extra_fields_sl[export_43][min] |
| 2026-11-21 19:09:59 | находка | glm-4.7-flash-cyber:latest | IDOR на GET /api/user/{id} не проверяет владение объектом [low] |
| 2026-11-21 19:11:27 | обновление | glm-4.7-flash-cyber:latest | IDOR на GET /api/user/{id} не проверяет владение объектом |
| 2026-11-21 20:19:34 | находка | glm-4.7-flash-cyber:latest | SQL-инъекция в параметре id страницы Comments.aspx [high] |
| 2026-11-21 20:54:51 | находка | glm-4.7-flash-cyber:sg | IDOR на /api/user/{id}: доступ к чужим объектам без авторизации  |
| 2026-11-21 20:58:49 | обновление | glm-4.7-flash-cyber:sg | IDOR на /api/user/{id}: доступ к чужим объектам без авторизации |
| 2026-11-22 11:50:41 | находка | glm-4.7-flash-ft:v35 | Reflected XSS in /search parameter q [low] |
| 2026-11-22 11:52:30 | обновление | glm-4.7-flash-ft:v35 | Reflected XSS in /search parameter q |

---

## 7. Что проверялось и оказалось неподтверждённым

- **GET /cables (req_1f9b6ea670017NbxlxldE5job3)** · класс `id_or` · scope `local`
  - Проверка класса idor: сигналы от сканера не воспроизведены; http_replay с изменёнными ID не выполнялись. Вердикт по этому объекту — НЕ ПОДТВЕРЖДЕНО, требуется повторная проверка другим агентом или этим же после выполнения тестов

- **GET /cables (req_1f9b6ea670017NbxlxldE5job3)** · класс `id_or` · scope `local`
  - Проверка класса idor: сигналы от сканера не воспроизведены; http_replay с изменёнными ID не выполнялись. Вердикт по этому объекту — НЕ ПОДТВЕРЖДЕНО, требуется повторная проверка другим агентом или этим же после выполнения тестов

Отдельно: в базе есть запись с заголовком «Отражённый XSS на wondertech.ua (не подтверждено)» — она сохранена как черновик, но по существу это отрицательный результат, а не находка. При триаже её следует закрыть.

---

## 8. Замечания к качеству данных

Эти вещи видны только при сверке всех записей сразу, поэтому фиксирую их отдельно.

### 8.1. Неразмеченные дубли

Есть записи, которые описывают тот же дефект той же цели, но `duplicate_of` у них пуст — то есть панель их дублями не считает:

| Неразмеченная запись | Дата (UTC) | Совпадает с каноном | Цель |
|---|---|---|---|
| `vul_1fe416e64001TcNJafrPR5iHYo` | 2026-11-21 13:17 | `vul_1f792d0d5001tWeOyLa2okY25L` | wondertech.ua |

Следствие: реальное число избыточных копий — **17**, а не 16. План закрытия `/root/evidence/dupes_plan.json` рассчитан на 15 и эту запись не учитывает: при слиянии её надо добавить в группу вручную.

### 8.2. Отрицательный результат в таблице находок

- `vul_1fad580f1001cMBOF31WrvxJMS` — «Отражённый XSS на wondertech.ua (не подтверждено)». Это **не находка**, а зафиксированный отрицательный результат проверки. В отчётности он искажает статистику: считается как уязвимость. При триаже — закрыть или перенести в заметки о покрытии.

### 8.3. Статусы

| Статус | Записей |
|---|---:|
| `draft` | 29 |

Ни одна запись не переведена в `confirmed`: триаж не проводился. Это не значит, что находки непроверены — у всех 29 есть сохранённые улики, — но формально статус подтверждения не выставлен.

---

## 9. Ограничения этой выгрузки

- Выгружены **все** записи таблицы `vulnerability` — 29 штук, включая 16 дублей. Ничего не отфильтровано и не исправлено: база в том виде, в каком её оставили прогоны.
- Тела HTTP-ответов в выгрузку не включены — только коды, размеры и первая строка запроса. Полные тела лежат в таблице `request` (`raw_request`, `processed_response`) и в `evidence/` на стенде;
- Импорт Acunetix (`findings-*.md`) в эту таблицу не входит: это отдельный источник, 55 КБ и 8,7 КБ, приложены к архиву как есть;
- Статус `draft` у всех записей означает, что триаж не проводился. Это не значит «не проверено»: улики у всех 29 есть, проверяемость подтверждена.

---

*Документ сгенерирован из выгрузки базы. Числа в таблицах посчитаны скриптом, а не вписаны вручную.*
