#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate paraphrased versions of the lab missions.

Why: the +80 XSS result was obtained with a prompt that spelled out every
command. Training on that exact wording would teach the model to copy a script,
not to work. The variants keep the same substance and the same tool contracts
but change phrasing, ordering and emphasis, so a model that learned the
*workflow* still passes while one that memorised the text does not.

Each variant keeps three invariants that the platform depends on:
  * the scope line (only the lab host);
  * the evidence step signature (/root/evid.sh <baseline> <exploit> <marker>);
  * the single-registration rule.
"""
import json
import os

DST = "/root/missions/variants"

SCOPE = ("Цель и scope: только http://127.0.0.1:8080 (VulnLab). Любые другие "
         "адреса запрещены — это нарушение scope.")

EVID = ("/root/evid.sh '<baseline_url>' '<exploit_url>' <marker>\n"
        "Session id подставляется сам. Аргумента --dir нет. Если напечатан usage — "
        "исправь аргументы и повтори; выдумывать id запрещено.")

RULES = ("Правила: у каждого bash есть description; одинаковые команды не повторяй "
         "(после третьего повтора инструмент отключается); каждая curl снимает код и "
         "размер через -w; регистрация ровно одна.")

VARIANTS = {
    "xss": [
        {
            "name": "v1_short",
            "body": """Проверь отражённый XSS на стенде.

{SCOPE}

Сделай так:
1) сними baseline страницы /search?q=hello (код и размер);
2) отправь payload <script>alert(1)</script> в тот же параметр и измерь снова;
3) сравни размер и число вхождений маркера;
4) собери улики:
{EVID}
5) зарегистрируй одну находку: CWE-79, severity high, в описании — оба размера и
   дельта, evidence_request_ids — реальные id;
6) короткий итог с числами.

{RULES}""",
        },
        {
            "name": "v2_analyst",
            "body": """Задача аналитика: доказать или опровергнуть наличие отражённого XSS
в поиске учебного стенда.

{SCOPE}

Нужны четыре измерения: страница без payload, страница с payload, размер каждого
ответа и число вхождений строки alert(1). Без хотя бы двух измерений вывод не
принимается.

Когда измерения сделаны — отправь их в панель улик:
{EVID}

Затем одна регистрация report_vulnerability с CWE-79 и этими id. В описании
укажи числа, а не общие слова.

{RULES}""",
        },
    ],
    "sqli": [
        {
            "name": "v1_short",
            "body": """Проверь SQL-инъекцию в параметре id на стенде.

{SCOPE}

1) baseline: /item?id=1 — код и размер;
2) истина: /item?id=1 AND 1=1;
3) ложь: /item?id=1 AND 1=2;
4) ошибка: /item?id=1' — ожидается код 500;
5) улики:
{EVID}
6) одна регистрация: CWE-89, severity high, в описании три кода и размера и текст
   ошибки, evidence_request_ids — реальные id;
7) итог с числами.

{RULES}""",
        },
        {
            "name": "v2_boolean",
            "body": """Нужно установить, есть ли boolean-based SQL-инъекция в /item?id=
учебного стенда.

{SCOPE}

Метод: пара запросов, которые отличаются только логикой, плюс контроль без
инъекции и проба кавычкой. Сравнивай коды и размеры ответов, а не слова.

Улики отправляются так:
{EVID}

После этого — ровно одна регистрация: CWE-89, severity high, в описании
измеренные числа и текст ошибки СУБД, evidence_request_ids — принятые панелью id.

{RULES}""",
        },
    ],
    "idor": [
        {
            "name": "v1_short",
            "body": """Проверь IDOR на стенде.

{SCOPE}

1) GET /api/user/1 — свой объект, код и размер;
2) GET /api/user/2 и /api/user/3 — чужие объекты;
3) посмотри тела: какие поля пришли без авторизации;
4) улики:
{EVID}
5) одна регистрация: CWE-639, severity high, в описании — какие объекты и поля
   доступны, evidence_request_ids — реальные id;
6) итог списком полей.

{RULES}""",
        },
        {
            "name": "v2_owner",
            "body": """Проверка контроля доступа: может ли неаутентифицированный клиент
получить данные чужих пользователей на учебном стенде?

{SCOPE}

Сравни ответы для нескольких идентификаторов пользователей, зафиксируй коды,
размеры и поля JSON. Отсутствие авторизации при успешном чтении чужих записей —
это и есть доказательство.

Улики:
{EVID}

Далее одна регистрация с CWE-639 и реальными id, в описании — перечень
доступных полей. Если доступа к чужим данным нет — регистрацию не делай, дай
отрицательный итог.

{RULES}""",
        },
    ],
}


def main():
    os.makedirs(DST, exist_ok=True)
    manifest = []
    for kind, items in VARIANTS.items():
        for item in items:
            text = item["body"].format(SCOPE=SCOPE, EVID=EVID, RULES=RULES)
            path = os.path.join(DST, "%s_%s.txt" % (kind, item["name"]))
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            manifest.append({"kind": kind, "variant": item["name"], "path": path,
                             "chars": len(text)})
    with open(os.path.join(DST, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print(json.dumps(manifest, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
