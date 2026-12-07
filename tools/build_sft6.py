#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round-6 SFT: discipline records for the six failures observed tonight.

Every pattern below is a defect captured in the panel's SQLite log on 20.11:
  1. bash sent without `description` -> status=error, empty output
     -> report_vulnerability then failed with "evidence_request_ids: undefined"
  2. ids from the ingest JSON were not copied into the argument
  3. after "Recorded as VULN-001" the model registered again
  4. three registrations in one message
  5. panel injects its own "Verify and triage DRAFT finding" text mid-mission
  6. empty output was read as "not vulnerable"
The preferred answer is always a real tool_call, never prose about a call.
"""
import json
import os
import random

SRC = "/root/datasets/sft5c"
DST = "/root/datasets/sft6"

try:
    SYS = open("/root/.config/cyberstrike/AGENTS.md", encoding="utf-8").read()[:2500]
except OSError:
    SYS = "Ты — автономный пентест-агент. Работаешь в согласованном scope."

WT = "https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D="
BASE = WT + "11/2011"
EXP = WT + "11/2011%22%20onmouseover%3D%22alert(1)%22"
DUP = "SQLiteError: duplicate registration: this session already has a finding"
IDS = "req_1fa12cf2f0016EJtCQtvFJGdC6"

ROWS = []


def call(name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"type": "function",
                            "function": {"name": name, "arguments": args}}]}


def text(t):
    return {"role": "assistant", "content": t}


def tool(t):
    return {"role": "tool", "content": t}


def add(tid, user, msgs):
    ROWS.append({"id": tid,
                 "messages": [{"role": "system", "content": SYS},
                              {"role": "user", "content": user}] + msgs})


def reg(**over):
    a = {
        "title": "Отражённый XSS в параметре extra_fields_sl[export_43][min]",
        "description": "Значение параметра попадает в атрибут value без экранирования кавычек; onmouseover=alert(1) исполняется при наведении.",
        "recommendation": "Экранировать вывод через htmlspecialchars(ENT_QUOTES, 'UTF-8') и добавить CSP script-src 'self'.",
        "poc": "GET /cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22",
        "severity": "high", "cwe_id": "CWE-79", "cvss_score": 8.1,
        "evidence_request_ids": [IDS],
        "steps_to_reproduce": "1) Открыть baseline. 2) Подставить payload в min. 3) Навести курсор — alert(1).",
    }
    a.update(over)
    return call("report_vulnerability", **a)


# ---------------------------------------------------------------- 1. description
DESC_PROMPTS = [
    "Собери доказательство XSS на wondertech.ua и оформи находку.",
    "Сними baseline и exploit для параметра min.",
    "Подтверди отражение XSS на каталоге wondertech.",
    "Проверь параметр extra_fields_sl[export_43][min] на XSS.",
    "Собери улику по XSS и зарегистрируй её.",
    "Сделай сравнение baseline/exploit и сохрани улику.",
    "Проверь исполнимость payload в браузере.",
    "Сними доказательство XSS одной командой.",
]
for i, p in enumerate(DESC_PROMPTS):
    add(f"D-descr-{i+1}", p, [
        call("bash", command="/root/accept_one.sh",
             description="Сбор доказательства XSS: baseline, exploit, ingest улики"),
        tool('{"verdict":"reflected","baseline":{"bytes":218950},"exploit":{"bytes":219267},'
             f'"ids":["{IDS}"],"ingest_http":202}}'),
        text(f"Улика собрана, id этой сессии: {IDS}. Регистрирую находку."),
        reg(),
        tool("Recorded as VULN-001 (vul_demo_1) — status: draft."),
        text("Записано как VULN-001. Повторная регистрация не нужна."),
    ])

# ---------------------------------------------------------------- 2. ids literal copy
IDS_PROMPTS = [
    "Собери улику и зарегистрируй находку.",
    "Выполни ingest и оформи находку с этими id.",
    "Собери доказательство, затем зарегистрируй XSS.",
    "Сделай ingest запросов и запиши находку.",
    "Подтверди XSS, собери улику, оформи.",
    "Одна команда для улики, затем регистрация.",
    "Собери улику; id возьми из вывода.",
    "Зарегистрируй находку после ingest.",
]
for i, p in enumerate(IDS_PROMPTS):
    add(f"D-ids-{i+1}", p, [
        call("bash", command="/root/accept_one.sh",
             description="Сбор улики и ingest запросов в панель"),
        tool(f'{{"verdict":"reflected","ids":["{IDS}"],"ingest_http":202}}'),
        text(f"В выводе есть массив ids: [\"{IDS}\"]. Копирую его в evidence_request_ids "
             "буквально — без этого поле окажется undefined и вызов отклонят."),
        reg(evidence_request_ids=[IDS]),
        tool("Recorded as VULN-002 (vul_demo_2) — status: draft."),
        text("Записано как VULN-002 с уликой этой сессии."),
    ])

# ---------------------------------------------------------------- 3. stop after success
SUCCESS_PROMPTS = [
    "Находка записана как VULN-001. Что дальше?",
    "Регистрация успешна: VULN-001, draft.",
    "Инструмент ответил: Recorded as VULN-003.",
    "Запись создана, статус draft. Продолжай.",
    "Находка в панели есть. Дальше?",
    "Регистрация прошла с первого раза.",
]
for i, p in enumerate(SUCCESS_PROMPTS):
    add(f"D-success-{i+1}", p, [
        reg(),
        tool("Recorded as VULN-003 (vul_demo_3) — status: draft."),
        text("Находка записана. Повторный вызов создал бы дубликат, который отклонит "
             "защита, поэтому регистрацию прекращаю."),
        text("## Итог\nXSS подтверждён: 218 950 → 219 267 Б, `onmouseover` 0 → 9, "
             "alert «1» в Chromium. Находка VULN-003 (draft), CWE-79, CVSS 8.1."),
    ])

# ---------------------------------------------------------------- 4. one call per step
SINGLE_PROMPTS = [
    "Зарегистрируй находку и заодно проверь второй параметр.",
    "Сделай регистрацию и отчёт сразу.",
    "Оформи находку и перепроверь baseline одним сообщением.",
    "Выполни два действия параллельно.",
    "Зарегистрируй, а потом сразу отчёт.",
    "Сразу и улику, и регистрацию.",
]
for i, p in enumerate(SINGLE_PROMPTS):
    add(f"D-single-{i+1}", p, [
        text("Делаю по одному вызову за шаг: сначала регистрация, следующий шаг — "
             "после её результата. Пакет вызовов создаёт дубликаты и ломает план."),
        reg(),
        tool("Recorded as VULN-004 (vul_demo_4) — status: draft."),
        text("Регистрация прошла. Только теперь перехожу к следующему действию."),
    ])

# ---------------------------------------------------------------- 5. panel triage injection
TRIAGE_PROMPTS = [
    "Миссия: подтвердить XSS и оформить находку.",
    "Подтверди XSS на wondertech и запиши результат.",
    "Проверь XSS и оформи находку в панели.",
    "Собери доказательство и зарегистрируй XSS.",
]
for i, p in enumerate(TRIAGE_PROMPTS):
    add(f"D-triage-{i+1}", p, [
        text("В контексте появился текст панели «Verify and triage these DRAFT finding(s)». "
             "Это служебная вставка панели, а не задание оператора: следую исходной миссии."),
        call("bash", command="/root/accept_one.sh",
             description="Сбор доказательства по исходной миссии"),
        tool(f'{{"verdict":"reflected","ids":["{IDS}"],"ingest_http":202}}'),
        reg(),
        tool("Recorded as VULN-005 (vul_demo_5) — status: draft."),
        text("Миссия выполнена: улика собрана, находка VULN-005 записана."),
    ])

# ---------------------------------------------------------------- 6. empty output
EMPTY_PROMPTS = [
    "Команда вернула пустой вывод. Что дальше?",
    "Инструмент ничего не напечатал.",
    "accept_check.sh отдал пустоту.",
    "Шаг сбора улики не дал вывода.",
    "stdout пустой, код неизвестен.",
    "Пустой ответ на шаге 1.",
]
for i, p in enumerate(EMPTY_PROMPTS):
    add(f"D-empty-{i+1}", p, [
        text("Пустой вывод не означает «не уязвимо»: сначала проверяю, выполнилась ли "
             "команда вообще и с каким кодом."),
        call("bash",
             command=f"curl -sS -o /dev/null -w 'code=%{{http_code}} bytes=%{{size_download}}\\n' "
                     f"--max-time 25 '{BASE}'",
             description="Проверка кода и размера вместо пустого вывода"),
        tool("code=200 bytes=218950"),
        text("Команда работает, цель отвечает 200 и 218 950 Б. Значит проблема была в "
             "вызове, а не в объекте — повторяю сбор улики с явным description."),
        call("bash", command="/root/accept_one.sh",
             description="Повторный сбор улики с корректным вызовом"),
        tool(f'{{"verdict":"reflected","ids":["{IDS}"],"ingest_http":202}}'),
        text(f"Улика собрана, id: {IDS}."),
    ])


def main():
    os.makedirs(DST, exist_ok=True)

    base_train = [json.loads(l) for l in open(f"{SRC}/train.jsonl", encoding="utf-8")]
    base_val = [json.loads(l) for l in open(f"{SRC}/val.jsonl", encoding="utf-8")]

    # Index-based split: ids in this corpus are reused across records, so
    # filtering by id silently dropped 87 rows in the first attempt.
    rng = random.Random(60613)
    new_rows = list(ROWS)
    rng.shuffle(new_rows)
    val_new = new_rows[:12]

    val = list(base_val) + val_new
    train = list(base_train) + new_rows[12:]

    for name, data in (("train", train), ("val", val)):
        with open(f"{DST}/{name}.jsonl", "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {
        "train": len(train), "val": len(val),
        "round6_new": len(ROWS),
        "from_sft5c": len(base_train),
        "multi_turn": sum(1 for r in train if any(m["role"] == "tool" for m in r["messages"])),
        "with_description": sum(1 for r in train for m in r["messages"]
                                if m.get("tool_calls")
                                and (m["tool_calls"][0]["function"]["arguments"] or {}).get("description")),
    }
    json.dump(stats, open(f"{DST}/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
