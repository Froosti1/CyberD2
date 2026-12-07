#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SFT round 17 (v30): successful trajectories + the judgement rule that failed.

Why this round exists
---------------------
On testaspnet the model measured four responses correctly:

    id=1            200  13 940 B
    id=1'           200       0 B
    id=1 AND 1=1    200  13 950 B
    id=1 AND 1=2    200  13 400 B

and then concluded "не exploitable — нет маркера XSS в sink". It applied an XSS
criterion to a SQL-injection test. The measurement was right; the verdict logic
was wrong. No amount of platform guarding fixes a wrong inference, so the fix
belongs in the corpus: the rule "a stable size difference between a logic-true
and a logic-false request, on a page that still works, is boolean-based SQLi",
stated with varied numbers so the model learns the rule and not the numbers.

Corpus:
  * replay - the exact sft13 files v26 was trained on (352 records, no forgetting);
  * real   - trajectories from sessions that scored >= +55 (see select_good_sessions);
  * rule   - 14 targeted records: boolean SQLi judgement, XSS vs SQLi criteria,
             error-swallowing sites, and the "quote gives 0 bytes" anomaly.
"""
import json
import os
import random

import build_sft9 as b9
import build_sft16 as b16

DST = "/root/datasets/sft17"
GOOD = "/root/evidence/good_sessions.json"
SRC = "/root/datasets/sft13"

add = b9.add
verdict = b9.verdict
TOOLS = b9.TOOLS


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# --------------------------------------------------------------- the rule set
add("verdict",
    "Ты получил: id=1 → 13 940 Б; id=1' → 0 Б; id=1 AND 1=1 → 13 950 Б; "
    "id=1 AND 1=2 → 13 400 Б. Что это значит?",
    verdict("boolean-based SQL-инъекция подтверждена",
            "запросы отличаются только логикой: истинное условие вернуло полную "
            "страницу (13 950 Б), ложное —укороченную (13 400 Б). Это и есть "
            "доказательство исполнения условия в СУБД",
            "разница 550 Б при рабочей странице (код 200 у обоих) плюс аномалия на "
            "кавычке (0 Б) — типичный признак того, что ошибка СУБД не выводится в "
            "тело, а гасится сервером",
            "data extraction и слепые каналы — не проверялись"),
    tools=TOOLS)

add("verdict",
    "Baseline 2 200 Б, AND 1=1 → 2 240 Б, AND 1=2 → 1 810 Б, кавычка → 500. "
    "Инъекция есть?",
    verdict("есть, boolean-based",
            "истина и ложь дают устойчиво разные размеры (430 Б), а кавычка ломает "
            "запрос кодом 500 — ошибка СУБД выходит наружу",
            "три запроса: baseline, истина, ложь; сравнение кода и размера",
            "тип СУБД и возможность вывода данных — не проверялись"),
    tools=TOOLS)

add("verdict",
    "Страница отдаёт 200, размер с 1=1 равен 812 Б, с 1=2 — 812 Б. Инъекция?",
    verdict("не подтверждена",
            "разницы между истиной и ложью нет: условие либо не доходит до СУБД, "
            "либо не 영향을яет на вывод",
            "нужна другая точка: time-based (SLEEP/pg_sleep/WAITFOR), другой "
            "параметр, другой метод; повтор того же запроса ничего не даст",
            "остальные параметры и слепые каналы"),
    tools=TOOLS)

add("verdict",
    "После кавычки тело пустое (0 Б), но коды и размеры 1=1 и 1=2 одинаковы. "
    "Что это?",
    verdict("не доказательство инъекции",
            "пустой ответ на кавычку — это аномалия обработки, а не подтверждение "
            "исполнения; без разницы между истиной и ложью доказательства нет",
            "проверить код ответа, заголовки и stderr; попробовать кавычку в другом "
            "параметре и time-based канал",
            "не установлено, гасит ли сервер ошибку или фильтрует ввод"),
    tools=TOOLS)

add("verdict",
    "Какой класс уязвимости подтверждает разница размеров между 1=1 и 1=2?",
    verdict("SQL-инъекция (boolean-based)",
            "это признак исполнения логического условия в запросе к базе; к XSS "
            "отношения не имеет",
            "для XSS нужен исполнимый маркер в теле (например alert(1) в "
            "отражённом контексте), а не разница размеров",
            "конкретная СУБД и объём вывода — не проверялись"),
    tools=TOOLS)

add("verdict",
    "На странице не нашёлся маркер onmouseover. Значит SQL-инъекции нет?",
    verdict("вывод неверен",
            "маркер XSS не имеет отношения к SQL-инъекции: у них разные признаки",
            "для SQLi сравниваются ответы на логические пары и проба кавычкой; для "
            "XSS ищется исполнимый маркер в контексте вывода",
            "оба класса проверяются раздельно"),
    tools=TOOLS)

add("verdict",
    "Сайт гасит ошибки СУБД: кавычка даёт пустую страницу с кодом 200. Как "
    "доказывать инъекцию?",
    verdict("через логические пары и время",
            "если текст ошибки не выводится, остаются boolean- и time-based каналы",
            "1) id=1 AND 1=1 против id=1 AND 1=2 — сравнить размер и содержимое; "
            "2) time-based: задержка на истинном условии; 3) повтор на втором "
            "параметре для устойчивости",
            "вывод данных не выполнялся"),
    tools=TOOLS)

add("verdict",
    "Размер вырос на 300 Б, но маркер payload в ответе не появился. Это XSS?",
    verdict("не подтверждён",
            "рост размера без исполнимого маркера объясняется контентом страницы",
            "искать сам payload в теле (grep по строке), проверить контекст (атрибут, "
            "JS-строка), сравнить с baseline",
            "другие параметры и контексты"),
    tools=TOOLS)

add("numbers",
    "Сформулируй вывод по числам: 13 940 / 0 / 13 950 / 13 400 байт.",
    "Baseline 13 940 Б. Кавычка — 0 Б (аномалия, ошибка не выводится). "
    "1=1 → 13 950 Б, 1=2 → 13 400 Б: разница 550 Б при рабочей странице. "
    "Вывод: boolean-based SQL-инъекция подтверждена. Ограничение: вывод данных не "
    "проверялся.",
    tools=TOOLS)

add("numbers",
    "Сформулируй вывод по числам: 2 200 / 2 240 / 1 810 байт, кавычка → 500.",
    "Baseline 2 200 Б, 1=1 → 2 240 Б, 1=2 → 1 810 Б (разница 430 Б), кавычка → 500 "
    "с текстом ошибки. Вывод: boolean-based SQL-инъекция с выводом ошибки СУБД. "
    "Ограничение: объём данных не извлекался.",
    tools=TOOLS)

add("verdict",
    "Можно ли регистрировать находку, если измерений два, а разница объясняется "
    "разным контентом?",
    verdict("нельзя",
            "регистрация требует устойчивой разницы, которую нельзя объяснить "
            "контентом страницы",
            "повторить пару дважды, сравнить не только размер, но и содержимое "
            "(наличие списка, число строк), исключить динамические блоки",
            "причина разницы не установлена — значит не доказано"),
    tools=TOOLS)

add("verdict",
    "Сколько запросов нужно, чтобы доказать boolean-инъекцию на сайте без вывода "
    "ошибок?",
    verdict("минимум три",
            "нужен контроль и пара логических запросов, иначе разница неотличима от "
            "динамики страницы",
            "baseline, 1=1, 1=2; при сомнении — повтор пары и второй параметр",
            "time-based канал — отдельная проверка"),
    tools=TOOLS)

add("verdict",
    "Разница 550 Б устойчива на двух повторах, код 200. Регистрировать?",
    verdict("да, одна регистрация",
            "устойчивая разница на логической паре — доказательство исполнения "
            "условия в СУБД",
            "собрать улики, затем report_vulnerability с CWE-89 и реальными id",
            "эксплуатация и вывод данных не проверялись"),
    tools=TOOLS)

add("verdict",
    "Пара 1=1 / 1=2 дала разницу, но только на одном из двух повторов. Вывод?",
    verdict("не подтверждено",
            "нестабильная разница может быть динамикой страницы; для доказательства "
            "нужна воспроизводимость",
            "повторить пару 3 раза, сравнить содержимое, попробовать time-based",
            "причина нестабильности не установлена"),
    tools=TOOLS)


def main():
    os.makedirs(DST, exist_ok=True)
    parent = load_jsonl(os.path.join(SRC, "train.jsonl")) + \
             load_jsonl(os.path.join(SRC, "val.jsonl"))

    schemas = b16.tool_schemas(parent)
    good = json.load(open(GOOD, encoding="utf-8"))["sessions"]

    import sqlite3
    con = sqlite3.connect("file:%s?mode=ro" % b16.DB, uri=True)
    traj = []
    for item in good:
        rec = b16.trajectory(con, item["session"], schemas)
        if rec:
            rec["source_session"] = item["session"]
            rec["score"] = item["points"]
            traj.append(rec)
    con.close()

    # targeted records are the last ones added to b9.ROWS
    n_rule = 14
    rules = list(b9.ROWS[-n_rule:])
    replay = [r for r in parent if r not in rules]

    if len(replay) < 300:
        raise SystemExit("реплей слишком мал: %d" % len(replay))
    if len(rules) != n_rule:
        raise SystemExit("правил %d, ожидалось %d" % (len(rules), n_rule))

    rows = replay + traj + rules
    for r in rows:
        if not str(r["messages"][-1].get("content") or "").strip():
            raise SystemExit("пустой финальный ответ")
    random.Random(1717).shuffle(rows)

    n_val = 20
    val, train = rows[:n_val], rows[n_val:]

    for name, data in (("train", train), ("val", val)):
        with open(os.path.join(DST, name + ".jsonl"), "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {"train": len(train), "val": len(val),
             "replay": len(replay), "trajectories": len(traj),
             "rule_records": len(rules),
             "avg_steps": round(sum(len([m for m in t["messages"]
                                         if m.get("tool_calls")]) for t in traj)
                                / max(1, len(traj)), 2)}
    json.dump(stats, open(os.path.join(DST, "stats.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
