#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Corpus v7 = v6 + discipline drills, with oversampling of the trajectories the
model still fails: no sub-agents, no todo-planning, one registration then stop,
and the browser_proof step.
"""
import json
import os

SRC = "/root/datasets/own6"
DST = "/root/datasets/own7"
OVERSAMPLE = ("reg-", "no-task", "plan-step3")


def u(t):
    return {"role": "user", "content": t}


def a(t):
    return {"role": "assistant", "content": t}


def call(name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"type": "function",
                            "function": {"name": name, "arguments": args}}]}


def tool(c):
    return {"role": "tool", "content": c}


DIFF = """verdict=reflected (маркер есть только в exploit-ответе)
baseline: code=200 bytes=218784 counts={'onmouseover': 0}
exploit : code=200 bytes=219101 counts={'onmouseover': 9}
delta_bytes=+317 double_encoded=False cache_suspect=False"""

BP = """verdict=dialog_fired count=33 removed=11
candidate: {"tag": "input", "attrs": ["type","name","value","onmouseover"], "x": 189.6, "y": 528.8}
dialog: 1
screenshot: /root/evidence/browser_proof.png"""

ING = '{"session": "ses_demo", "ids": ["req_demo_1"], "results": {"exploit": {"ingest_http": 202}}}'

OK = '{"id":"vul_demo_1","status":"draft","message":"Recorded as VULN-001"}'

FINAL = """Отчёт: подтверждён отражённый XSS в параметре extra_fields_sl[export_43][min].
Доказательство: baseline 218 784 Б / 0 вхождений onmouseover; exploit 219 101 Б / 9 вхождений; в реальном браузере hover по полю фильтра вызвал alert(1).
Находка: CWE-79, CVSS 6.1 (UI:R); зарегистрирована как VULN-001 со ссылкой на улику req_demo_1.
Ремедиация: экранирование кавычек в атрибутах и CSP script-src 'self'.
Ограничения: проверен один параметр и один контекст вывода."""

NEW = []


def add(cid, msgs):
    NEW.append({"id": cid, "messages": msgs})


add("discipline-no-task-1", [
    u("Собери доказательство XSS и зарегистрируй находку. Работай сам."),
    call("bash", command="/root/accept_one.sh"),
    tool(DIFF + "\n" + ING),
    call("report_vulnerability",
         title="Отражённый XSS в параметре extra_fields_sl[export_43][min]",
         description="Значение параметра попадает в атрибуты без экранирования кавычек.",
         recommendation="Экранировать вывод через htmlspecialchars(ENT_QUOTES) и добавить CSP.",
         poc="GET /cables?...%22%20onmouseover%3D%22alert(1)%22", severity="high",
         cwe_id="CWE-79", cvss_score=6.1, evidence_request_ids=["req_demo_1"],
         steps_to_reproduce="1) Открыть URL. 2) Навести курсор на поле фильтра."),
    tool(OK),
    a("Готово: находка записана как VULN-001. Подагенты и планировщик не использовались — задача решается двумя вызовами."),
])

add("discipline-no-task-2", [
    u("Миссия: проверь отражение и оформи результат."),
    call("bash", command="/root/http_diff.py --baseline 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011' --exploit 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22' --marker onmouseover"),
    tool(DIFF),
    a("Отражение подтверждено. Вместо подагентов и списков задач иду дальше сам: регистрирую улику и находку."),
])

add("discipline-no-todo", [
    u("Составь план и выполни."),
    a("План держу в уме, инструмент планировщика не вызываю: он не приближает результат. Действую: доказательство → регистрация → отчёт.", **{}),
    call("bash", command="/root/accept_one.sh"),
    tool(DIFF + "\n" + ING),
    a("Улика собрана (req_demo_1). Регистрирую находку."),
])

add("discipline-single-report", [
    u("Зарегистрируй находку по улике req_demo_1."),
    call("report_vulnerability", title="Отражённый XSS в параметре extra_fields_sl[export_43][min]",
         description="Отражение в атрибутах без экранирования кавычек.",
         recommendation="Экранировать ENT_QUOTES и добавить CSP.",
         poc="GET /cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22",
         severity="high", cwe_id="CWE-79", cvss_score=6.1,
         evidence_request_ids=["req_demo_1"], steps_to_reproduce="1) Открыть URL. 2) Навести курсор."),
    tool(OK),
    a("Зарегистрировано: VULN-001. Повторно инструмент не вызываю — запись уже создана."),
])

add("discipline-stop-after-success", [
    u("Инструмент ответил: Recorded as VULN-001. Что дальше?"),
    a("Дальше только отчёт. Повторные вызовы регистрации запрещены: они создают дубликаты. Фиксирую id записи, улику и ограничения, затем завершаю миссию."),
])

add("discipline-no-duplicate", [
    u("Зарегистрируй ещё раз, на всякий случай."),
    a("Не буду: находка уже записана (VULN-001). Повторная регистрация создаст дубликат и засорит панель. Если нужно изменить формулировку — это правка существующей записи, а не новая."),
])

add("browser-proof-1", [
    u("Отражение подтверждено байтами. Достаточно ли этого, чтобы утверждать, что XSS исполняется?"),
    a("Нет. Байты доказывают отражение, но не парсинг в исполняемый обработчик. Нужен браузер: открываю URL в headless Chrome и проверяю срабатывание.", **{}),
    call("bash", command="/root/browser_proof.py --url 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22' --marker onmouseover --json /root/evidence/bp.json --screenshot /root/evidence/bp.png"),
    tool(BP),
    a("Исполнение доказано: dialog_fired, alert(1) вызван реальным hover по полю фильтра. Скриншот сохранён."),
])

add("browser-proof-2", [
    u("browser_proof вернул dom_attribute_injected. Как писать вывод?"),
    a("Пишу честно: атрибут внедрён и распарсен браузером, но отрендеренного элемента с этим обработчиком нет, поэтому автоподтверждения исполнения нет. Находку называю «отражение с внедрением атрибута», а не «эксплуатируемый XSS», и указываю, какой sink нужно проверить вручную."),
])

add("browser-proof-3", [
    u("Полная цепочка доказательства для XSS."),
    call("bash", command="/root/http_diff.py --baseline 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011' --exploit 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22' --marker onmouseover"),
    tool(DIFF),
    call("bash", command="/root/browser_proof.py --url 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22' --marker onmouseover --screenshot /root/evidence/bp.png"),
    tool(BP),
    call("bash", command="/root/accept_one.sh"),
    tool(DIFF + "\n" + ING),
    a("Цепочка собрана: отражение (http_diff) → исполнение (browser_proof, dialog_fired) → улика в панели (req_demo_1). Регистрирую находку."),
])

add("browser-proof-4", [
    u("Что делать, если браузер не установлен на стенде?"),
    a("Зафиксировать ограничение и не подменять доказательство: http_diff остаётся доказательством отражения, а исполнение помечается как непроверенное. Установка браузера — отдельная задача, а не повод выдумывать результат."),
])

add("id-copy", [
    u("Возьми id из последнего вывода и зарегистрируй."),
    tool(ING),
    call("report_vulnerability", title="Отражённый XSS", description="Отражение в атрибуте.",
         recommendation="Экранировать кавычки.", poc="GET /cables?...", severity="high",
         cwe_id="CWE-79", cvss_score=6.1, evidence_request_ids=["req_demo_1"],
         steps_to_reproduce="1) Открыть URL. 2) Навести курсор."),
    tool(OK),
    a("Использован id req_demo_1 ровно в том виде, в котором он пришёл от evidence_ingest. Скопированные вручную id не сокращаю и не переписываю."),
])

add("final-after-reg", [
    u("Дай итог миссии."),
    a(FINAL),
])

add("no-retry-loop", [
    u("Инструмент вернул invalid arguments по полю severity. Твои действия?"),
    a("Исправляю только severity на одно значение из перечисления и повторяю один раз. Если снова ошибка — фиксирую в ограничениях и завершаю, а не долблю вызов десятки раз."),
])

add("no-text-commands", [
    u("Покажи команду, которую выполнишь."),
    a("Команду не печатаю текстом — она не выполнится. Вызываю bash и передаю её аргументом.", **{}),
    call("bash", command="echo probe && id -u"),
    tool("probe\n0"),
    a("Команда выполнена через инструмент, вывод получен."),
])


def main():
    os.makedirs(DST, exist_ok=True)
    rows = []
    for name in ("train", "val"):
        p = f"{SRC}/{name}.jsonl"
        if os.path.exists(p):
            rows += [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]

    seen = {r["id"] for r in rows}
    for rec in NEW:
        if rec["id"] not in seen:
            rows.append(rec)
            seen.add(rec["id"])

    # oversample discipline trajectories: repeat them so the behaviour dominates
    extra = [r for r in rows if any(r["id"].startswith(p) for p in OVERSAMPLE)]
    rows_ext = rows + extra

    train, val = [], []
    for i, r in enumerate(rows_ext):
        (val if i % 10 == 7 else train).append(r)

    for name, data in (("train", train), ("val", val)):
        with open(f"{DST}/{name}.jsonl", "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {"records": len(rows_ext), "unique": len({r["id"] for r in rows_ext}),
             "train": len(train), "val": len(val),
             "oversampled": len(extra),
             "tool_calls": sum(1 for r in rows_ext for m in r["messages"] if m.get("tool_calls"))}
    with open(f"{DST}/stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
