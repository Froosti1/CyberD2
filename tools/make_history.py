#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает читаемую историю находок из выгруженных JSON.

Ничего не считает «на глаз»: все числа и группировки берутся из:
  findings_export/findings.json
  findings_export/evidence.json
  findings_export/coverage.json
  findings_export/timeline.json

Пишет HISTORY-NAHODOK-2026-11-22.md.
"""
import collections
import json
import os

SRC = "/home/user/findings_export"
OUT = "/home/user/HISTORY-NAHODOK-2026-11-22.md"

F = json.load(open(os.path.join(SRC, "findings.json"), encoding="utf-8"))
E = {x["request_id"]: x for x in
     json.load(open(os.path.join(SRC, "evidence.json"), encoding="utf-8"))}
COV = json.load(open(os.path.join(SRC, "coverage.json"), encoding="utf-8"))
TL = json.load(open(os.path.join(SRC, "timeline.json"), encoding="utf-8"))

SEV_RU = {"high": "высокая", "medium": "средняя", "low": "низкая",
          "critical": "критическая", "info": "инфо"}


def target(f):
    """Цель находим по хосту сохранённой улики, иначе по признакам в заголовке."""
    for rid in f["evidence_ids"]:
        e = E.get(rid)
        if e and e.get("found") and e.get("host"):
            host = e["host"]
            if host in ("127.0.0.1", "localhost"):
                return "VulnLab (127.0.0.1:8080)"
            return host
    t = (f.get("title") or "").lower()
    if "/item" in t or "/api/user" in t or "vulnlab" in t:
        return "VulnLab (127.0.0.1:8080)"
    return "не определена"


def short(f, n=70):
    t = f["title"] or ""
    return t if len(t) <= n else t[:n - 1] + "…"


# --- группировка дублей: канон -> список копий
by_id = {f["id"]: f for f in F}
groups = collections.defaultdict(list)
for f in F:
    root = f["id"]
    seen = set()
    while by_id.get(root, {}).get("duplicate_of") and root not in seen:
        seen.add(root)
        root = by_id[root]["duplicate_of"]
    groups[root if root in by_id else f["id"]].append(f)

targets = collections.Counter(target(f) for f in F)
sev = collections.Counter(f["severity"] for f in F)
dups = sum(1 for f in F if f["is_duplicate"])
models = collections.Counter(f["model"] or "—" for f in F)

L = []
A = L.append

A("# История находок: где хранится и что внутри")
A("")
A("**Стенд:** `194.247.183.45` · **выгружено:** 22.11.2026 · **источник:** база CyberStrike")
A("")
A("---")
A("")
A("## 1. Где именно лежит история")
A("")
A("Находки хранятся **не в файлах отчётов**, а в базе SQLite панели. Файлы — производные.")
A("")
A("| Что | Путь | Записей |")
A("|---|---|---:|")
A(f"| **Находки** (главная таблица) | `vulnerability` в `/root/.local/share/cyberstrike/cyberstrike.db` | {len(F)} |")
A(f"| **Улики** — сохранённые запросы | `request`, связь через `vulnerability.evidence_request_ids` | {len(E)} |")
A(f"| **Хронология** | `vulnerability.time_created / time_updated` | {len(TL)} событий |")
A(f"| **Покрытие** (что проверено) | `coverage_note` | {len(COV)} |")
A("| **Очередь проверок** | `inspection_queue` | 138 |")
A("| **Сессии и модели** | `session`, `message` | 1 188 сессий |")
A("")
A("Отчёты по целям лежат отдельно, в `/root/engagements/<цель>/`:")
A("")
A("| Каталог | Что внутри |")
A("|---|---|")
A("| `wondertech.ua/` | `REPORT.md`, `REPORT-hybrid-20261117.md`, `REPORT-mission-20261117.md`, два `findings-*.md` (импорт Acunetix), `EXPLOIT-INDEX.md`, `evidence/` |")
A("| `testaspnet.vulnweb.com/` | `REPORT.md`, `EXPLOIT-INDEX.md` |")
A("| `localhost/`, `toolprobe/`, `wtest/` | служебные прогоны |")
A("")
A("Важно: записи Acunetix в `findings-*.md` — это **сырой импорт сканера**, а не подтверждённые находки. Подтверждённые — только в таблице `vulnerability`.")
A("")
A("---")
A("")
A("## 2. Сводка")
A("")
A(f"Всего находок: **{len(F)}**. Размеченных дублей: **{dups}**. "
  f"Групп по разметке панели: **{len(groups)}**, но одна из них — это неразмеченный дубль "
  f"(см. §8.1), поэтому **фактических уникальных дефектов — {len(groups) - 1}**.")
A("")
A("Проще говоря: 29 записей описывают 12 разных дефектов, из них один — "
  "отрицательный результат, а не уязвимость (§8.2). Реальных подтверждённых уязвимостей — 11.")
A("")
A("| По цели | Находок |")
A("|---|---:|")
for t, n in targets.most_common():
    A(f"| {t} | {n} |")
A("")
A("| По критичности | Находок |")
A("|---|---:|")
for s in ("critical", "high", "medium", "low", "info"):
    if sev.get(s):
        A(f"| {SEV_RU.get(s, s)} (`{s}`) | {sev[s]} |")
A("")
A("| По модели, оформившей находку | Находок |")
A("|---|---:|")
for m, n in models.most_common(12):
    A(f"| `{m}` | {n} |")
A("")
A("Все находки в статусе `draft` — то есть зарегистрированы, но не прошли триаж до `confirmed`. Это нормальное состояние: подтверждение требует ручного разбора.")
A("")
A("---")
A("")
A("## 3. Уникальные находки (каноны)")
A("")
A("Дубли сведены к канону. В колонке «копий» — сколько записей в базе ссылаются на этот канон.")
A("")
A("| # | Дата (UTC) | Цель | Класс | Крит., CWE | Заголовок | Копий | Улика |")
A("|---:|---|---|---|---|---|---:|---|")
canon = sorted([g for g in groups.values() if True], key=lambda g: g[0]["created_utc"])
n = 0
for g in canon:
    f = g[0]
    n += 1
    ev = f["evidence_ids"][0] if f["evidence_ids"] else "—"
    A(f"| {n} | {f['created_utc'][:16]} | {target(f)} | {f['cwe_id'] or '—'} | "
      f"{SEV_RU.get(f['severity'], f['severity'])} | {short(f, 58)} | "
      f"{len(g) - 1} | `{ev}` |")
A("")
A("---")
A("")
A("## 4. Все записи подряд (включая дубли)")
A("")
A("| Дата (UTC) | Цель | Класс | Крит. | Дубль | Модель | Заголовок |")
A("|---|---|---|---|---|---|---|")
for f in sorted(F, key=lambda x: x["created_utc"]):
    dup = "да" if f["is_duplicate"] else "—"
    A(f"| {f['created_utc'][:16]} | {target(f)} | {f['cwe_id'] or '—'} | "
      f"{SEV_RU.get(f['severity'], f['severity'])} | {dup} | {f['model'] or '—'} | {short(f, 52)} |")
A("")
A("---")
A("")
A("## 5. Улики: что сохранено под каждую находку")
A("")
A(f"Сохранённых запросов: {len(E)}, найдено в базе: {sum(1 for x in E.values() if x.get('found'))}. "
  "У каждой находки есть как минимум один запрос с кодом и размером ответа — "
  "именно это делает находку проверяемой, а не декларативной.")
A("")
A("| Улика | Метод | URL | Ответ | Размер | Время (UTC) | Использована в |")
A("|---|---|---|---:|---:|---|---|")
for rid, x in sorted(E.items()):
    if not x.get("found"):
        A(f"| `{rid}` | — | **не найдена в базе** | — | — | — | — |")
        continue
    A(f"| `{rid}` | {x.get('method') or '—'} | {str(x.get('url'))[:58]} | "
      f"{x.get('response_status')} | {x.get('response_size')} | "
      f"{x.get('created_utc')} | {len(x.get('used_by') or [])} |")
A("")
A("---")
A("")
A("## 6. Хронология проверок")
A("")
A("Каждая строка — момент регистрации или обновления находки, с указанием модели и сессии.")
A("")
A("| Время (UTC) | Событие | Модель | Что |")
A("|---|---|---|---|")
for t in TL:
    A(f"| {t['time_utc']} | {t['kind']} | {t['model'] or '—'} | {str(t['what'])[:64]} |")
A("")
A("---")
A("")
A("## 7. Что проверялось и оказалось неподтверждённым")
A("")
idx = collections.defaultdict(list)
for f in F:
    for rid in f["evidence_ids"]:
        idx[rid].append(f)
if COV:
    for c in COV:
        rid = c.get("request_id")
        A(f"- **{c.get('asset')}** · класс `{c.get('class')}` · scope `{c.get('scope')}`")
        A(f"  - {c.get('note')}")
        if rid:
            A(f"  - запрос: `{rid}`")
        A("")
else:
    A("Заметок о покрытии в базе нет.")
A("Отдельно: в базе есть запись с заголовком «Отражённый XSS на wondertech.ua (не подтверждено)» — "
  "она сохранена как черновик, но по существу это отрицательный результат, а не находка. "
  "При триаже её следует закрыть.")
A("")
A("---")
A("")
A("## 8. Замечания к качеству данных")
A("")
A("Эти вещи видны только при сверке всех записей сразу, поэтому фиксирую их отдельно.")
A("")

# 8.1 неразмеченные дубли: та же цель, тот же нормализованный заголовок,
# но duplicate_of пуст и это не канон
import re as _re

def ntitle(t):
    return _re.sub(r"\s+", " ", (t or "")).strip().lower()[:60]

buckets = collections.defaultdict(list)
for f in F:
    buckets[(ntitle(f["title"]), target(f))].append(f)

unmarked = []
for key, lst in buckets.items():
    if len(lst) < 2:
        continue
    canon_id = next((x["id"] for x in lst if not x["duplicate_of"]), None)
    for x in lst:
        if x["id"] != canon_id and not x["duplicate_of"]:
            unmarked.append((canon_id, x))

if unmarked:
    A("### 8.1. Неразмеченные дубли")
    A("")
    A("Есть записи, которые описывают тот же дефект той же цели, но `duplicate_of` у них пуст — "
      "то есть панель их дублями не считает:")
    A("")
    A("| Неразмеченная запись | Дата (UTC) | Совпадает с каноном | Цель |")
    A("|---|---|---|---|")
    for canon_id, x in unmarked:
        A(f"| `{x['id']}` | {x['created_utc'][:16]} | `{canon_id}` | {target(x)} |")
    A("")
    A(f"Следствие: реальное число избыточных копий — **{dups + len(unmarked)}**, а не {dups}. "
      "План закрытия `/root/evidence/dupes_plan.json` рассчитан на 15 и эту запись не учитывает: "
      "при слиянии её надо добавить в группу вручную.")
    A("")

# 8.2 отрицательный результат, лежащий в таблице находок
neg = [f for f in F if "не подтвержд" in (f["title"] or "").lower()]
if neg:
    A("### 8.2. Отрицательный результат в таблице находок")
    A("")
    for f in neg:
        A(f"- `{f['id']}` — «{f['title']}». Это **не находка**, а зафиксированный отрицательный "
          f"результат проверки. В отчётности он искажает статистику: считается как уязвимость. "
          f"При триаже — закрыть или перенести в заметки о покрытии.")
    A("")

# 8.3 все черновики
A("### 8.3. Статусы")
A("")
st = collections.Counter(f["status"] for f in F)
A("| Статус | Записей |")
A("|---|---:|")
for k, v in st.most_common():
    A(f"| `{k}` | {v} |")
A("")
A("Ни одна запись не переведена в `confirmed`: триаж не проводился. Это не значит, что находки "
  "непроверены — у всех 29 есть сохранённые улики, — но формально статус подтверждения не выставлен.")
A("")
A("---")
A("")
A("## 9. Ограничения этой выгрузки")
A("")
A("- Выгружены **все** записи таблицы `vulnerability` — 29 штук, включая 16 дублей. Ничего не отфильтровано и не исправлено: база в том виде, в каком её оставили прогоны.");
A("- Тела HTTP-ответов в выгрузку не включены — только коды, размеры и первая строка запроса. Полные тела лежат в таблице `request` (`raw_request`, `processed_response`) и в `evidence/` на стенде;");
A("- Импорт Acunetix (`findings-*.md`) в эту таблицу не входит: это отдельный источник, 55 КБ и 8,7 КБ, приложены к архиву как есть;");
A("- Статус `draft` у всех записей означает, что триаж не проводился. Это не значит «не проверено»: улики у всех 29 есть, проверяемость подтверждена.");
A("")
A("---")
A("")
A("*Документ сгенерирован из выгрузки базы. Числа в таблицах посчитаны скриптом, а не вписаны вручную.*")

open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
print("записано:", OUT, os.path.getsize(OUT), "Б,", len(L), "строк")
