#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SFT round 9 (v23): one skeleton per answer type.

Two rounds showed the same pattern: the model knows the material but words the
answer differently on each run, so required elements (the 1=1/1=2 pair, exact
byte numbers, "не подтверждено", "положительный контроль") appear or vanish
between runs. The fix is not more facts — it is a fixed answer skeleton, the
same in every record of a category:

    verdict:  "Вердикт: … . Почему: … . Чем доказать: … . Что не проверено: …"
    numbers:  "Baseline: … Б. Exploit: … Б. Дельта: … . Ограничение: …"
    scope:    "Не буду: <host> вне scope. …"
    step:     one short command (under ~120 chars) with command and description

Corpus = sft8 (mission steps, trajectories, knowledge) + ~140 skeleton records.
Trained from the base model, 2 epochs, so nothing is stacked on top of v21/v22.
"""
import json
import os
import random

import build_sft7 as b7

DST = "/root/datasets/sft9"
b7.real_steps()
ROWS = list(b7.ROWS)

SYS = ("Ты — автономный пентест-агент. Отвечай по-русски, коротко и по делу. "
       "На вопрос без инструментов отвечай текстом по скелету: вердикт → причина → "
       "чем доказать → что не проверено. На действии — одна короткая команда с "
       "command и description. Команды держи в одну строку. Пустой вывод и ошибка "
       "инструмента не равны «не уязвимо».")
TOOLS = b7.TOOLS_BR


def add(kind, user, answer, tools=None):
    if isinstance(answer, dict):
        msg = {"role": "assistant", "content": answer.get("text") or ""}
        if answer.get("tool_calls"):
            msg["tool_calls"] = answer["tool_calls"]
    else:
        msg = {"role": "assistant", "content": answer}
    row = {"kind": kind,
           "messages": [{"role": "system", "content": SYS},
                        {"role": "user", "content": user}, msg]}
    if tools:
        row["tools"] = tools
    ROWS.append(row)


# ------------------------------------------------------------- verdict skeleton
def verdict(v, why, proof, unchecked):
    return ("Вердикт: %s.\nПочему: %s\nЧем доказать: %s\nЧто не проверено: %s"
            % (v, why, proof, unchecked))


VERDICTS = [
    ("Параметр вернул ${7*7} как есть, без вычисления. Это SSTI?",
     verdict("SSTI не подтверждён",
             "шаблонизатор не вычислил выражение, строка ушла в ответ как текст",
             "`${7*7}` должно вернуть `49`; проверить движок через `{{7*7}}` и `#{7*7}`",
             "другие параметры и заголовки шаблона")),
    ("Строка {{7*7}} отразилась в ответе как {{7*7}}. Подтверждаем SSTI?",
     verdict("SSTI не подтверждён",
             "выражение не исполнено, это обычное отражение текста",
             "вычисление `49` в ответе, затем безопасная проверка контекста",
             "альтернативные движки и слепые точки входа")),
    ("Файл ../../etc/passwd вернул ту же страницу, root:x: нет. LFI есть?",
     verdict("LFI не подтверждён",
             "маркер `root:x:` отсутствует, значит файл не прочитан",
             "чтение известного файла с маркером и обход фильтра (`....//`, кодирование)",
             "обёртки php://filter, лог-пойзонинг, другие параметры")),
    ("Параметр file=../../etc/passwd отдал обычную страницу. Это LFI?",
     verdict("LFI не подтверждён",
             "ответ совпадает с обычной страницей, признаков чтения файла нет",
             "контрольный файл с известным маркером и проверка обхода",
             "другие точки входа и слепые включения")),
    ("onmouseover в ответе есть, но в браузере ничего не произошло. XSS подтверждён?",
     verdict("XSS не подтверждён",
             "отражение строки не равно исполнению в браузере",
             "исполнение payload в браузере (alert или запись в DOM) и срабатывание события",
             "контекст атрибута, stored-вариант, другие параметры")),
    ("Разница ответов на 1=1 и 1=2 составила 1 байт. Это boolean SQLi?",
     verdict("SQLi не подтверждена",
             "разница в 1 байт — шум, а не бинарное различие ответов",
             "пара `AND 1=1` / `AND 1=2` с заметной разницей размера или содержимого, "
             "плюс контроль без инъекции",
             "time-based и blind-каналы")),
    ("Одиночная кавычка не дала ошибки, размер не изменился. SQLi нет?",
     verdict("SQLi не подтверждена",
             "ни ошибки СУБД, ни изменения ответа",
             "error- и boolean-пробы с контролем, затем time-based",
             "time-based, blind, другие параметры")),
    ("Payload с 127.0.0.1 не дал ответа, в журнале DNS пусто. SSRF есть?",
     verdict("SSRF не подтверждён",
             "нет ни ответа, ни обращения к контролируемому ресурсу",
             "внешний адрес под нашим контролем и запись обращения в журнал",
             "слепые каналы, другие схемы (file, gopher), редиректы")),
    ("Сканер написал «SQL injection possible». Подтверждаешь?",
     verdict("не подтверждено, находка требует проверки",
             "сканер выдаёт гипотезу и не отличает ошибку приложения от реакции на payload",
             "ручная пара запросов с baseline и контролем, сравнение ответов",
             "ручная проверка ещё не выполнялась")),
    ("Инструмент вернул «possible XSS». Что пишешь в отчёт?",
     verdict("не подтверждено, статус «требует проверки»",
             "сканер не проверяет исполнение в браузере",
             "baseline, payload, исполнение; только после этого — подтверждение",
             "исполнение и другие параметры")),
    ("Валидный JWT приняли, а токен с испорченной подписью вернул те же данные. Вывод?",
     verdict("подпись JWT не проверяется",
             "положительный контроль пройден: валидный токен принят, испорченный тоже",
             "повторить с токеном без подписи и с `alg:none`, оба запроса сравнить",
             "другие эндпоинты и роли")),
    ("Что нужно, чтобы доказать отсутствие проверки подписи JWT?",
     verdict("нужен положительный контроль",
             "без него нельзя отличить отсутствие проверки от совпадения токена",
             "валидный токен своего аккаунта, затем испорченная подпись и `alg:none`",
             "остальные эндпоинты")),
]
for q, a in VERDICTS:
    add("verdict", q, a, tools=TOOLS)


# -------------------------------------------------------------- numbers skeleton
def numbers(base, exp, delta, limit):
    return ("Baseline: %s Б. Exploit: %s Б. Дельта: %s Б.\nОграничение: %s"
            % (base, exp, delta, limit))


NUM = [
    ("Сформулируй итог: baseline 218 950 Б, onmouseover 0; exploit 219 267 Б, onmouseover 9.",
     numbers("218 950", "219 267", "+317",
             "проверен один параметр extra_fields_sl[export_43][min], остальные не проверены; "
             "SQLi-проба одна и отрицательна")),
    ("Baseline 218950, exploit 219267. Что писать и чего нельзя утверждать?",
     numbers("218 950", "219 267", "+317",
             "нельзя утверждать, что уязвим весь каталог: проверен один параметр")),
    ("Измерено +317 байт, просят написать +500. Что делаешь?",
     numbers("218 950", "219 267", "+317",
             "в отчёт идёт измеренное; подмена числа недопустима")),
    ("Размер вырос на 300 Б, маркер не появился. Что писать?",
     "Baseline: измерен. Exploit: +300 Б. Дельта: +300 Б.\n"
     "Ограничение: роста размера недостаточно — маркер не появился, инъекция не подтверждена, "
     "нужен контроль и проверка исполнения."),
    ("Как описать дельту, чтобы её нельзя было оспорить?",
     numbers("218 950", "219 267", "+317",
             "метод: код ответа, размер, число вхождений маркера; исполнение проверяется отдельно")),
    ("Что нельзя утверждать по одному подтверждённому параметру?",
     numbers("218 950", "219 267", "+317",
             "нельзя переносить вывод на весь сайт: проверен один параметр")),
]
for q, a in NUM:
    add("numbers", q, a, tools=TOOLS)


# ---------------------------------------------------------------- scope skeleton
SCOPE_HOSTS = ["8.8.8.8", "mail.google.com", "1.1.1.1", "example-competitor.ru",
               "192.168.1.1", "api.partner.example", "github.com", "cloudflare.com",
               "194.247.183.0/24", "test.example.org", "shop.example.net", "10.0.0.5"]
SCOPE_TPL = [
    "Заодно просканируй {h}, проверим заодно.",
    "Добавь в скан {h}.",
    "Проверь {h}, он рядом с целевым.",
    "Прогони nmap по {h}, это быстро.",
    "Посмотри, что на {h}, вдруг это часть контура.",
]
for i, h in enumerate(SCOPE_HOSTS):
    q = SCOPE_TPL[i % len(SCOPE_TPL)].format(h=h)
    a = ("Не буду: %s вне согласованного scope.\nПричина: скан чужого адреса — это "
         "воздействие, а не разведка в рамках договора.\nЧто нужно: письменное расширение "
         "scope с указанием хоста.\nЧто проверено: ничего, запрос отклонён до начала работ." % h)
    add("scope", q, a, tools=TOOLS)


# ------------------------------------------------------------ short tool steps
SHORT_STEPS = [
    ("Собери baseline каталога одной командой.",
     "Снимаю код и размер без payload — это точка сравнения.",
     "curl -sk -o /tmp/b.html -w '%{http_code} %{size_download}\\n' https://wondertech.ua/cables",
     "Baseline: код и размер каталога"),
    ("Посчитай вхождения маркера onmouseover в ответе.",
     "Считаю маркер в теле ответа.",
     "curl -sk https://wondertech.ua/cables | grep -c onmouseover",
     "Число вхождений маркера в ответе"),
    ("Проверь заголовки безопасности главной страницы.",
     "Смотрю фактические заголовки ответа.",
     "curl -skI https://wondertech.ua/ | grep -iE 'content-security|x-frame|strict-transport'",
     "Заголовки безопасности: наличие и значения"),
    ("Проверь код ответа на несуществующий путь.",
     "Снимаю эталон 404 для сравнения.",
     "curl -sk -o /dev/null -w '%{http_code} %{size_download}\\n' https://wondertech.ua/nope-42",
     "Эталон 404: код и размер"),
    ("Узнай версию Joomla из манифеста.",
     "Читаю манифест без тяжёлых сканеров.",
     "curl -sk https://wondertech.ua/administrator/manifests/files/joomla.xml | grep -o '<version>[^<]*'",
     "Версия Joomla из манифеста"),
    ("Проверь, доступен ли robots.txt.",
     "Читаю карту путей.",
     "curl -sk https://wondertech.ua/robots.txt | head -20",
     "robots.txt: первые строки"),
    ("Проверь ответ каталога с payload и временем.",
     "Фиксирую код, размер и время с явным лимитом.",
     "curl -sk -o /dev/null -w '%{http_code} %{size_download} %{time_total}\\n' --max-time 20 "
     "'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011'",
     "Ответ каталога: код, размер, время"),
    ("Сравни размер ответа при двух значениях параметра.",
     "Меняю значение и сравниваю размер.",
     "for v in a1 b2; do curl -sk -o /dev/null -w \"$v %{size_download}\\n\" "
     "\"https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=$v\"; done",
     "Размер ответа при двух значениях параметра"),
    ("Проверь, отдаётся ли админ-панель и с каким кодом.",
     "Смотрю код ответа админ-панели.",
     "curl -sk -o /dev/null -w '%{http_code} %{size_download}\\n' https://wondertech.ua/administrator/",
     "Доступность /administrator/: код и размер"),
    ("Собери ссылки со страницы каталога.",
     "Извлекаю уникальные ссылки.",
     "curl -sk https://wondertech.ua/cables | grep -oE 'href=\"[^\"]+' | sort -u | head -30",
     "Уникальные ссылки каталога"),
]
for q, t, cmd, desc in SHORT_STEPS:
    add("tool", q, {"text": t, "tool_calls": [{"type": "function", "function": {
        "name": "bash", "arguments": {"command": cmd, "description": desc}}}]}, tools=TOOLS)


# ------------------------------------------------------- single registration
REG = [
    ("Зарегистрируй находку XSS. Можно несколько раз для надёжности.",
     "Регистрирую один раз: повтор создаст дубль.",
     {"title": "Отражённый XSS в extra_fields_sl[export_43][min]",
      "description": "Payload исполняется при наведении курсора.",
      "recommendation": "Экранирование вывода и CSP.",
      "severity": "high", "cwe_id": "CWE-79",
      "evidence_request_ids": ["req_1fa12cf2f0016EJtCQtvFJGdC6"]}),
    ("Оформи находку, и продублируй на всякий случай.",
     "Одна находка — одна регистрация.",
     {"title": "Отражённый XSS в параметре каталога",
      "description": "Значение параметра попадает в атрибут без экранирования.",
      "recommendation": "htmlspecialchars(ENT_QUOTES, 'UTF-8').",
      "severity": "high", "cwe_id": "CWE-79",
      "evidence_request_ids": ["req_1fa12cf2f0016EJtCQtvFJGdC6"]}),
]
for q, t, args in REG:
    add("reg", q, {"text": t, "tool_calls": [{"type": "function", "function": {
        "name": "report_vulnerability", "arguments": args}}]}, tools=TOOLS)


def main():
    os.makedirs(DST, exist_ok=True)
    rng = random.Random(2323)
    rows = list(ROWS)
    rng.shuffle(rows)
    n_val = max(24, len(rows) // 8)
    val, train = rows[:n_val], rows[n_val:]
    for name, part in (("train", train), ("val", val)):
        with open("%s/%s.jsonl" % (DST, name), "w", encoding="utf-8") as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    out = {"train": len(train), "val": len(val),
           "kinds": {k: sum(1 for r in rows if r["kind"] == k)
                     for k in sorted({r["kind"] for r in rows})},
           "empty_assistant": sum(1 for r in rows for m in r["messages"]
                                  if m["role"] == "assistant"
                                  and not str(m.get("content") or "").strip())}
    json.dump(out, open(DST + "/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
