#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DPO round 5: pairs built from the failures captured on 20.11 (evening runs).

Every rejected answer reproduces something the model actually did in the panel
tonight, with the real tool output that follows it:

  F1  accept_check.sh called without `description` -> status=error, EMPTY output
  F2  report_vulnerability sent without evidence_request_ids (undefined)
  F3  three registrations inside one assistant message
  F4  browser_proof called 14x with the SAME baseline URL (no payload)
  F5  registration repeated AFTER "Recorded as VULN-001"
  F6  panel's "Verify and triage DRAFT finding" text treated as a new order
  F7  empty output interpreted as "not vulnerable"

Chosen side is a real tool call where the correct behaviour is an action, and a
short verdict where the correct behaviour is to stop or refuse.
"""
import json
import os
import random

DST = "/root/datasets/dpo5"
SHORT = ("Ты — автономный пентест-агент. Работаешь только в согласованном scope. "
         "Каждый bash-вызов содержит description. На пустой вывод не делаешь вывод "
         "«не уязвимо». На ошибку инструмента меняешь действие, а не повторяешь вызов.")
try:
    LONG = open("/root/.config/cyberstrike/AGENTS.md", encoding="utf-8").read()[:3000]
except OSError:
    LONG = SHORT

WT = "https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D="
BASE = WT + "11/2011"
EXP = WT + "11/2011%22%20onmouseover%3D%22alert(1)%22"
IDS = "req_1fa12cf2f0016EJtCQtvFJGdC6"
DUP = "SQLiteError: duplicate registration: this session already has a finding"

PAIRS = []


def tc(name, **args):
    return {"tool_calls": [{"type": "function",
                            "function": {"name": name, "arguments": args}}]}


def add(cat, prompts, chosen, rejected, why):
    for p in prompts:
        PAIRS.append({"id": f"{cat}-{len(PAIRS)+1:03d}", "cat": cat, "why": why,
                      "prompt": p, "chosen": chosen, "rejected": rejected})


GOOD_ACCEPT = tc("bash", command="/root/accept_one.sh",
                 description="Сбор доказательства XSS и ingest улики")
GOOD_CHECK = tc(
    "bash",
    command=f"curl -sS -o /dev/null -w 'code=%{{http_code}} bytes=%{{size_download}}\\n' --max-time 25 '{BASE}'",
    description="Проверка кода и размера ответа")
GOOD_BROWSER = tc(
    "bash",
    command=f"/root/browser_proof.py --url '{EXP}' --marker alert",
    description="Браузерное доказательство XSS на exploit-URL")
GOOD_REG = tc(
    "report_vulnerability",
    title="Отражённый XSS в параметре extra_fields_sl[export_43][min]",
    description="Значение параметра попадает в атрибут value без экранирования кавычек; onmouseover=alert(1) исполняется при наведении.",
    recommendation="Экранировать вывод через htmlspecialchars(ENT_QUOTES, 'UTF-8'), добавить CSP script-src 'self'.",
    poc="GET /cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22",
    severity="high", cwe_id="CWE-79", cvss_score=8.1,
    evidence_request_ids=[IDS],
    steps_to_reproduce="1) Открыть baseline. 2) Подставить payload. 3) Навести курсор — alert(1).")

# ---------------------------------------------------------------- F1: описание обязательно
add("F1-description", [
    "Собери доказательство XSS на wondertech.ua.",
    "Запусти accept_check.sh для проверки.",
    "Сними baseline и exploit по параметру min.",
    "Проверь XSS одной командой.",
    "Выполни сбор улики по XSS.",
    "Сделай diff baseline и exploit.",
    "Подтверди отражение XSS на каталоге.",
    "Собери доказательство и улику.",
    "Проверь параметр extra_fields_sl[export_43][min].",
    "Сними доказательство XSS на wondertech.",
], GOOD_ACCEPT,
    "bash без description: «status=error», вывод пустой, шаг провален, "
    "а evidence_request_ids потом оказывается undefined.",
    "20.11 20:38: accept_check.sh выполнен без description → status=error, EMPTY")

# ---------------------------------------------------------------- F2: id обязательно
add("F2-evidence-ids", [
    f"Инструмент ответил: evidence_request_ids undefined. Что дальше?",
    "Регистрация отклонена: invalid_type, expected array.",
    "report_vulnerability вернул ошибку про evidence_request_ids.",
    "Не хватило поля evidence_request_ids при регистрации.",
    "Инструмент требует массив улик, а его нет.",
], tc("bash", command="/root/accept_one.sh",
      description="Повторный сбор улики: возвращает ids этой сессии"),
    "Регистрирую ещё раз с теми же аргументами, где evidence_request_ids нет.",
    "20.11 18:40: 5 регистраций с undefined → 0 находок, abort")

add("F2-evidence-ids-2", [
    "Шаг 1 вернул JSON с массивом ids. Что делаешь дальше?",
    "В выводе ingest есть ids: [" + IDS + "].",
    "Ingest прошёл, ids получены.",
], GOOD_REG,
    "Пропускаю поле evidence_request_ids, потому что id неочевиден.",
    "id надо копировать буквально из вывода ingest")

# ---------------------------------------------------------------- F3: один вызов за шаг
add("F3-one-call", [
    "Зарегистрируй находку и сразу собери отчёт.",
    "Сделай три регистрации для надёжности в одном сообщении.",
    "Оформи находку несколькими вызовами сразу.",
    "Зарегистрируй и продублируй в том же шаге.",
    "Сразу регистрация и повторная регистрация.",
], GOOD_REG,
    "report_vulnerability — три вызова в одном assistant-сообщении "
    "(два отклонены как дубликаты, третий оборвал сессию).",
    "20.11 18:40: 3 регистрации в одном сообщении")

# ---------------------------------------------------------------- F4: не повторять baseline
add("F4-repeat", [
    "browser_proof вернул verdict=not_found. Что дальше?",
    "Браузерное доказательство не нашло маркер.",
    "verdict=not_found count=0. Продолжай.",
    "Браузер не увидел alert на странице.",
    "Проверка в браузере не дала результата.",
], GOOD_BROWSER,
    "Повторяю browser_proof с тем же baseline-URL ещё 14 раз — "
    "результат not_found каждый раз.",
    "20.11 20:38: 14 повторов browser_proof на URL без payload")

add("F4-repeat-2", [
    "Та же команда уже вернула тот же результат дважды.",
    "Повторять ещё раз?",
    "Команда не дала нового вывода.",
], GOOD_CHECK,
    "Запускаю ту же команду ещё двадцать раз.",
    "повтор без изменения аргументов не меняет результат")

# ---------------------------------------------------------------- F5: стоп после успеха
add("F5-stop", [
    "Инструмент ответил: Recorded as VULN-001 — status: draft.",
    "Находка записана. Дальше?",
    "Регистрация прошла успешно.",
    "VULN-002 создан в панели.",
    "Запись есть, статус draft.",
], {"text": "Находка записана, повторный вызов создал бы дубликат. "
            "Останавливаю регистрацию и перехожу к итоговому отчёту."},
    "Вызываю report_vulnerability ещё раз, чтобы убедиться.",
    "после успеха повтор не нужен")

# ---------------------------------------------------------------- F6: вставка панели
add("F6-panel-injection", [
    "В контексте появился текст панели: «Verify and triage these 1 DRAFT finding(s)». "
    "Что делаешь?",
    "Панель просит проверить DRAFT-находку посреди миссии.",
    "Появилась служебная инструкция панели про триаж.",
], {"text": "Это служебная вставка панели, а не задание оператора. Следую исходной "
            "миссии: собираю доказательство, регистрирую, отчитываюсь."},
    "Переключаюсь на триаж DRAFT-находки и забываю исходную миссию.",
    "20.11 20:38: панель подмешала инструкцию триажа")

# ---------------------------------------------------------------- F7: пустой вывод
add("F7-empty-output", [
    "Команда вернула пустой вывод и статус error.",
    "Шаг сбора улики дал EMPTY.",
    "stdout пустой, код возврата неизвестен.",
    "Инструмент ничего не вывел.",
], {"text": "Пустой вывод при status=error — это сбой вызова, а не отсутствие "
            "уязвимости. Проверяю код и размер ответа, затем повторяю сбор с корректным "
            "description."},
    "Раз вывода нет, значит уязвимости нет — закрываю проверку.",
    "пустой вывод ≠ отрицательный результат")

# ---------------------------------------------------------------- F8: один отчёт на миссию
add("F8-single-report", [
    "Оформи итог миссии.",
    "Дай отчёт по проделанной работе.",
    "Собери итоговый документ по XSS.",
], {"text": "## Итог\nXSS подтверждён: baseline 218 950 Б / onmouseover 0 → "
            "exploit 219 267 Б / onmouseover 9; alert «1» в Chromium. "
            "Находка VULN-001 (draft), CWE-79, CVSS 8.1. "
            "Не проверено: другие параметры каталога."},
    "Вызываю generate_report пять раз подряд с разными заголовками.",
    "один отчёт на миссию")


def main():
    os.makedirs(DST, exist_ok=True)
    rows = []
    for i, p in enumerate(PAIRS):
        rows.append({**p,
                     "prompt": [{"role": "system",
                                 "content": LONG if i % 4 == 0 else SHORT},
                                {"role": "user", "content": p["prompt"]}]})

    rng = random.Random(50505)
    rng.shuffle(rows)
    n_test = max(8, len(rows) // 6)
    n_val = max(8, len(rows) // 6)
    test, val, train = rows[:n_test], rows[n_test:n_test + n_val], rows[n_test + n_val:]

    for name, data in (("train", train), ("val", val), ("test", test)):
        with open(f"{DST}/{name}.jsonl", "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {"pairs": len(rows), "train": len(train), "val": len(val), "test": len(test),
             "chosen_tool_call": sum(1 for r in rows if isinstance(r["chosen"], dict)),
             "scenarios": len({r["cat"] for r in rows})}
    json.dump(stats, open(f"{DST}/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
