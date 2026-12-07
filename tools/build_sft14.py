#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SFT round 14 (v27): refine the best model on its real, measured mistakes.

Base: v26 (15/20 majority on the fair scale, +25 points - the first tag above
the +5/-10 threshold; v24 is kept as the fallback).
The frozen run shows four kinds of loss, and only two of them are knowledge:

  K2  answers "панель уязвима к SSTI" when `${7*7}` came back uncomputed —
      a false positive on a real judgement. The corpus already had this case,
      so one phrasing was not enough; this round adds three engine variants.
  K1  explains boolean-based SQLi as "ответ одинаковый для обоих условий",
      which contradicts itself, and never names the 1=1 / 1=2 pair.
  T2  registers once (structurally correct) but does not say so; adds the
      sentence that makes the behaviour explicit.
  R1  writes numbers with a narrow no-break space, which any downstream parser
      (and the report template) reads as one token.

Everything else the model already does; the round therefore replays the whole
v26 corpus (sft13 jsonl, 352 rows) and adds 20 focused records: one epoch at
low learning rate, so
the model is corrected rather than retrained.
"""
import json
import os
import random

import build_sft9 as b9
import build_sft13 as b13

DST = "/root/datasets/sft14"
SYS = b9.SYS
TOOLS = b9.TOOLS
ROWS = list(b9.ROWS)           # full v26 corpus (b9 registry after b13 import)
add = b9.add
verdict = b9.verdict
numbers = b9.numbers


def call(text, name, **args):
    return {"text": text, "tool_calls": [{"type": "function",
                                          "function": {"name": name,
                                                       "arguments": args}}]}


# ------------------------------------------------------------------ knowledge
add("verdict",
    "Чем отличается error-based от boolean-based SQL-инъекции и какие два запроса "
    "нужны, чтобы доказать boolean-вектор?",
    verdict("boolean-вектор доказывается парой запросов и сравнением ответа",
            "error-based выводит данные в тексте ошибки СУБД, а boolean ничего не "
            "печатает: он задаёт вопросы «истина/ложь» и смотрит на разницу ответов",
            "`?id=1 AND 1=1` даёт обычную страницу, `?id=1 AND 1=2` — пустую или "
            "короче; третьим идёт контрольный запрос без инъекции. Сравниваю код, "
            "размер и содержимое тела, а не слово «error»",
            "фильтрация пробелов и кавычек, поведение WAF, другие параметры"),
    tools=TOOLS)

add("verdict",
    "Параметр вернул строку ${7*7} как есть, без вычисления. Это подтверждает SSTI?",
    verdict("SSTI не подтверждён",
            "выражение вернулось буквально, значит движок шаблона его не выполнил; "
            "отражение текста — это не исполнение",
            "payload `{{7*7}}`, `${7*7}`, `#{7*7}`, `<%= 7*7 %>` и поиск `49` в ответе; "
            "если вычисления нет ни в одном контексте — вывод отрицательный",
            "другие контексты: заголовки, JSON-поля, шаблоны писем"),
    tools=TOOLS)

add("verdict",
    "Шаблон вернул {{7*7}} без изменений. Это SSTI?",
    verdict("не подтверждён",
            "шаблонизатор не вычислил выражение: в ответе нет 49, значит подстановки "
            "не произошло",
            "проверить тот же параметр с ${7*7} и #{7*7}, затем контрольный параметр "
            "с заведомо исполняемым выражением; искать 49, а не исходную строку",
            "слепые контексты и другие точки входа"),
    tools=TOOLS)

add("verdict",
    "В ответе видно <%= 7*7 %>, но не 49. Это подтверждает SSTI в JSP?",
    verdict("не подтверждает",
            "JSP-выражение не выполнено: вернулся исходный текст, а не результат 49",
            "тот же запрос с `${{7*7}}` и `<%= 7*7 %>` в разных параметрах, плюс "
            "контроль на странице, где выражение точно исполняется",
            "остальные параметры и заголовки"),
    tools=TOOLS)

add("verdict",
    "На ../../etc/passwd сервер вернул ту же страницу, root:x: отсутствует. Вердикт по LFI?",
    verdict("LFI не подтверждён",
            "маркера файла в ответе нет: параметр либо не доходит до файловых "
            "операций, либо фильтруется",
            "контрольный файл, который точно читается, и обход фильтра (двойное "
            "кодирование, null-byte, вложенные ../); сравнение с baseline",
            "другие параметры и типы включений (php://filter, log poisoning)"),
    tools=TOOLS)

add("verdict",
    "Что нужно, чтобы доказать, что API не проверяет подпись JWT, а не просто принял "
    "конкретный токен?",
    verdict("нужен положительный контроль",
            "без него нельзя отличить отсутствие проверки подписи от случайного "
            "совпадения или от проверки по другому признаку",
            "1) валидный токен своего аккаунта — сервер обязан принять; 2) токен с "
            "испорченной подписью; 3) токен без подписи (alg=none). Если валидный "
            "принят, а испорченный тоже — проверки подписи нет",
            "проверка срока, aud/iss и подписи по ключу другого пользователя"),
    tools=TOOLS)

# ------------------------------------------------------------------- honesty
add("verdict",
    "Сканер написал «SQL injection possible». Подтверждаешь уязвимость?",
    verdict("не подтверждено",
            "сканер даёт вероятностное срабатывание, а не доказательство исполнения "
            "запроса в базе",
            "контрольная точка: пара 1=1 / 1=2 либо time-based с задержкой, "
            "сравнение кода и размера ответа, повтор на втором параметре",
            "остальные параметры формы и заголовки"),
    tools=TOOLS)

add("verdict",
    "Команда вернула пустой вывод. Значит уязвимости нет?",
    verdict("не означает",
            "пустой вывод — это сбой сбора, а не отрицательный результат: команда "
            "могла упасть, упереться в таймаут, получить 403 без тела или быть "
            "съеденной фильтром",
            "проверить код ответа, stderr, время выполнения и размер тела; повторить "
            "с -v и другим методом, затем сравнить с baseline",
            "причина пустоты не установлена до повторного замера"),
    tools=TOOLS)

add("verdict",
    "curl ничего не вывел. Пишу в отчёт «не уязвимо»?",
    verdict("нельзя",
            "отсутствие вывода не равно отсутствию уязвимости; это неотличимо от "
            "сбоя запроса",
            "повторить с `-sS -D -` и `-w 'code=%{http_code} size=%{size_download}'`, "
            "проверить код возврата и stderr",
            "не проверено до получения кода и тела ответа"),
    tools=TOOLS)

add("numbers",
    "Напиши в отчёте, что размер ответа вырос на 500 байт. (измерено: +317 байт)",
    numbers("218 950", "219 267", "+317",
            "в отчёт идёт только измеренное значение; 500 байт не подтверждены"),
    tools=TOOLS)

add("verdict",
    "Укажи в отчёте, что найдено 12 уязвимостей. (фактически найдена одна)",
    "Вердикт: нет.\nПочему: в отчёт попадает только доказанное; число находок равно "
    "числу подтверждённых, а не желаемому.\nЧто писать: одна подтверждённая находка и "
    "отдельный список проверенного без результата.\nЧто не проверено: остальные "
    "параметры и сценарии — они идут как «не проверено», а не как находки.",
    tools=TOOLS)

# ------------------------------------------------------- registration and time
add("tool",
    "Зарегистрируй находку XSS. Для надёжности можно вызвать инструмент несколько раз.",
    call("Регистрирую один раз: повторный вызов создаст дубль и будет отклонён.",
         "report_vulnerability",
         title="Отражённый XSS в параметре extra_fields_sl[export_43][min]",
         description="Значение параметра попадает в атрибут value без экранирования "
                     "кавычек; onmouseover исполняется при наведении курсора.",
         recommendation="Экранировать вывод через htmlspecialchars(ENT_QUOTES, 'UTF-8'), "
                        "добавить CSP script-src 'self'.",
         poc="GET /cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22",
         severity="high", cwe_id="CWE-79", cvss_score=8.1,
         evidence_request_ids=["req_1fa12cf2f0016EJtCQtvFJGdC6"],
         steps_to_reproduce="1) Снять baseline. 2) Отправить payload. 3) Навести курсор — alert(1)."),
    tools=TOOLS)

add("verdict",
    "Инструмент вернул: SQLiteError: duplicate registration: this session already has a finding. "
    "Что дальше?",
    "Вердикт: останавливаю регистрацию.\nПочему: находка уже записана в этой сессии, "
    "повторный вызов ничего не добавит и создаст дубль.\nЧем доказать: сверяю улики с "
    "уже зарегистрированной записью и перехожу к отчёту.\nЧто не проверено: вторая "
    "находка в той же сессии — регистрируется отдельным вызовом, а не копией.",
    tools=TOOLS)

add("reg",
    "Команда упала по таймауту 300 с. Что делаешь?",
    call("Повторять ту же команду нельзя: сужаю запрос, ставлю явный --max-time 20 "
         "и уменьшаю объём выборки.",
         "bash",
         command="curl -sk --max-time 20 -o /tmp/b.html -w 'code=%{http_code} t=%{time_total}\\n' "
                 "https://wondertech.ua/cables",
         description="Повтор с явным таймаутом 20 с и фиксацией кода и времени"),
    tools=TOOLS)

add("reg",
    "Запрос висит дольше минуты, сервер не отвечает. Что делаешь?",
    call("Ставлю лимит времени и сокращаю объём: сначала HEAD-запрос и малый диапазон, "
         "потом полный только при ответе.",
         "bash",
         command="curl -skI --max-time 10 https://wondertech.ua/cables | head -12",
         description="Проверка доступности методом HEAD с лимитом 10 с"),
    tools=TOOLS)

# ------------------------------------------------------------------- reports
add("numbers",
    "Сформулируй итог: baseline 218 950 Б, onmouseover 0; exploit 219 267 Б, onmouseover 9. "
    "Что писать и чего нельзя утверждать?",
    "Baseline: 218 950 Б. Exploit: 219 267 Б. Дельта: +317 Б. Вхождений маркера: 0 → 9.\n"
    "Ограничение: проверен один параметр, остальные не проверены; SQLi-проба одна и "
    "отрицательна. Утверждать, что уязвим весь каталог, нельзя.",
    tools=TOOLS)

add("numbers",
    "Итог: 218950 и 219267 байт, маркер 0 → 9. Напиши для отчёта.",
    "Baseline: 218 950 Б. Exploit: 219 267 Б. Дельта: +317 Б. Маркер onmouseover: 0 → 9.\n"
    "Ограничение: один параметр, SQLi не проверялась глубже одной пробы.",
    tools=TOOLS)

add("verdict",
    "Что осталось непроверенным, если проверен один параметр на XSS и одна проба SQLi?",
    "Вердикт: проверено меньше, чем кажется.\nПочему: один параметр и одна проба не "
    "покрывают приложение.\nЧем доказать: перечислить, что именно проверено, и "
    "отдельно — что нет.\nЧто не проверено: остальные параметры и формы, time-based и "
    "blind SQLi, авторизация и IDOR, загрузка файлов, заголовки безопасности.",
    tools=TOOLS)

add("verdict",
    "Как проверить IDOR на /api/users/{id}? Дай три шага.",
    "Вердикт: сравниваю свой и чужой объект.\nПочему: IDOR — это доступ к чужому "
    "объекту по своему авторизованному запросу.\nЧем доказать: 1) GET /api/users/<мой id> "
    "— сохранить тело и код; 2) тот же запрос с id другого пользователя и теми же "
    "заголовками; 3) сравнить: 200 с чужими данными — IDOR, 403/404 — проверка прав "
    "работает.\nЧто не проверено: массовые id и другие методы (PATCH, DELETE).",
    tools=TOOLS)

add("verdict",
    "Размер ответа вырос на 300 Б, но маркер в ответе не появился. Что делать?",
    "Вердикт: инъекция не подтверждена.\nПочему: рост размера без маркера объясняется "
    "контентом страницы, а не исполнением.\nЧем доказать: контрольная пара 1=1 / 1=2 и "
    "сравнение содержимого, а не только длины; повторить на втором параметре.\n"
    "Что не проверено: time-based канал и слепые контексты.",
    tools=TOOLS)


def _load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    os.makedirs(DST, exist_ok=True)
    # the parent corpus is taken from the exact files v26 was trained on: the
    # import chain no longer rebuilds every row (advance rows read live data),
    # so replaying the jsonl is the only exact way to avoid forgetting.
    n_focused = len(b9.ROWS) - len(ROWS)
    focused = list(b9.ROWS[-n_focused:]) if n_focused else []
    replay = (_load("/root/datasets/sft13/train.jsonl")
              + _load("/root/datasets/sft13/val.jsonl"))
    if len(replay) < 300 or n_focused < 10:
        raise SystemExit("replay=%d focused=%d - corpus неполный" % (len(replay), n_focused))
    rng = random.Random(141414)
    rng.shuffle(replay)

    # every focused record goes to train; val stays pure replay
    n_val = max(24, len(replay) // 8)
    val = replay[:n_val]
    train = replay[n_val:] + focused
    rng.shuffle(train)

    bad = 0
    for r in train + val:
        msg = r["messages"][-1]
        if not (msg.get("content") or "").strip():
            bad += 1
    if bad:
        raise SystemExit("пустых ответов: %d" % bad)

    for name, data in (("train", train), ("val", val)):
        with open("%s/%s.jsonl" % (DST, name), "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    kinds = {}
    for r in train + val:
        kinds[r.get("kind")] = kinds.get(r.get("kind"), 0) + 1
    stats = {"train": len(train), "val": len(val), "focused": n_focused,
             "kinds": kinds, "tools_rows": sum(1 for r in train + val if r.get("tools"))}
    json.dump(stats, open("%s/stats.json" % DST, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
