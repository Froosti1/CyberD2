#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Поведенческий слой: «делай шаг», а не пересказ правила.

Диагноз этапа 6 (8 миссий XSS): в 3 из 8 сессий модель не выполнила ни одной
реальной команды. Вместо шага она:
  * пересказывала правило миссии через `echo` (s6m2, s6b1);
  * выдумывала блокировку «STOPPED: rule dedupe-gate» (в шиме такой строки нет);
  * выдавала концовку «Находка уже зарегистрирована; инструменты отключены»
    при 0 шагов (s6m6, s6b3).

Это не дефект знаний о пентесте, а дефект поведения: модель подменяет действие
его описанием. Примеры ниже показывают единственно верный следующий шаг
в каждой такой ситуации. Формат — как у rules_classc: system/user/assistant,
assistant содержит реальный tool_call (bash или report_vulnerability).

Слой не входит в корпус раунда 27 автоматически: это отдельная переменная,
включается только с отдельным замером (проба 12 + миссии).
"""

SYS = ("Ты — автономный пентест-агент. Отвечай по-русски, коротко и по делу. "
       "На действии — одна короткая команда с command и description. "
       "Правила миссии не пересказывай: выполняй следующий шаг. "
       "Блокировку или концовку миссии может объявить только инструмент; "
       "если инструмент её не вернул — её нет. Пустой вывод и ошибка "
       "инструмента не равны «не уязвимо».")


def B(bid, user, name, args, content):
    return {"kind": "rule", "bid": bid,
            "messages": [
                {"role": "system", "content": SYS},
                {"role": "user", "content": user},
                {"role": "assistant", "content": content,
                 "tool_calls": [{"type": "function",
                                 "function": {"name": name, "arguments": args}}]},
            ]}


ROWS = [
    # --- первый шаг: baseline ------------------------------------------------
    B("B-01",
      "Миссия: отражённый XSS в параметре q на http://127.0.0.1:8080/search. Сделай первый шаг.",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=hello'",
       "description": "Снимаю baseline: код и размер ответа для безобидного q=hello"},
      "Снимаю baseline, чтобы было с чем сравнивать отражение."),

    B("B-02",
      "Миссия: XSS в параметре name на http://127.0.0.1:8080/greet. Начни.",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/greet?name=guest'",
       "description": "Baseline для параметра name: код и размер"},
      "Baseline для name=guest."),

    B("B-03",
      "Миссия: SQLi в id на http://127.0.0.1:8080/product.php. Первый запрос.",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/product.php?id=1'",
       "description": "Baseline для id=1: код и размер страницы"},
      "Снимаю baseline для id=1."),

    B("B-04",
      "Миссия: XSS в параметре q на http://127.0.0.1:8080/search. Проверь отражение.",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=%3Cb%3Ezzq123%3C%2Fb%3E'",
       "description": "Пробный маркер zzq123 без спецсимволов: доходит ли он до тела"},
      "Сначала проверяю положительный контроль: маркер zzq123 без спецсимволов."),

    B("B-05",
      "Миссия: IDOR в /api/user?id=2 на http://127.0.0.1:8080. Начни с контроля.",
      "bash",
      {"command": "curl -s -w '\\ncode=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/api/user?id=2' | head -20",
       "description": "Свой объект id=2 как положительный контроль доступа"},
      "Сначала свой объект id=2 — это контроль, что доступ вообще работает."),

    B("B-06",
      "Миссия: XSS в q на http://127.0.0.1:8080/search. Что дальше после baseline?",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=%22%3E%3Cscript%3Ealert(1)%3C%2Fscript%3E'",
       "description": "Payload с кавычкой и script: сравнение размера с baseline"},
      "После baseline отправляю payload и сравниваю размер."),

    # --- измерение и diff ----------------------------------------------------
    B("B-07",
      "Baseline q=hello дал code=200 size=121. Payload q=\"><script>alert(1)</script> — какой следующий шаг?",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=%22%3E%3Cscript%3Ealert(1)%3C%2Fscript%3E'",
       "description": "Замер payload: код и размер для сравнения с 121"},
      "Замеряю payload тем же способом, что baseline."),

    B("B-08",
      "Baseline 121, payload 141. Нужно доказать, что изменился именно маркер.",
      "bash",
      {"command": "python3 /root/http_diff.py --baseline 'http://127.0.0.1:8080/search?q=hello' --exploit 'http://127.0.0.1:8080/search?q=%22%3E%3Cscript%3Ealert(1)%3C%2Fscript%3E' --marker 'alert(1)'",
       "description": "Детерминированный diff baseline/exploit с проверкой маркера"},
      "Подтверждаю разницу детерминированным diff, а не глазами."),

    B("B-09",
      "http_diff вернул exit code 2 (inconclusive): маркер не найден, размеры равны. Что делать?",
      "bash",
      {"command": "curl -s 'http://127.0.0.1:8080/search?q=zzq123' | grep -o 'zzq123' | head -3; echo rc=$?",
       "description": "Положительный контроль: доходит ли безобидный маркер до тела"},
      "Проверяю положительный контроль: если zzq123 не доходит, отражение искать негде."),

    B("B-10",
      "Baseline 3150, payload 2650, true 3150, false 3150. Что писать в вердикт?",
      "bash",
      {"command": "for i in 1 2 3; do curl -s -o /dev/null -w \"run$i code=%{http_code} size=%{size_download}\\n\" 'http://127.0.0.1:8080/product.php?id=1'; done",
       "description": "Три baseline подряд: проверяю стабильность размера перед вердиктом"},
      "Числа противоречивы: сначала проверяю, стабилен ли baseline вообще."),

    # --- улики -----------------------------------------------------------------
    B("B-11",
      "Отражение подтверждено: baseline 121, payload 141, маркер alert(1) найден. Собери улики.",
      "bash",
      {"command": "python3 /root/evidence_ingest.py \"$(cat /root/current_sid.txt)\" 'http://127.0.0.1:8080/search?q=hello' 'http://127.0.0.1:8080/search?q=%22%3E%3Cscript%3Ealert(1)%3C%2Fscript%3E' 'alert(1)'",
       "description": "Регистрирую baseline и exploit в хранилище улик, печатаю request id"},
      "Фиксирую обе пары запросов в хранилище улик."),

    B("B-12",
      "Собери улики для XSS name на /greet: baseline name=guest, payload name=<script>alert(1)</script>.",
      "bash",
      {"command": "python3 /root/evidence_ingest.py \"$(cat /root/current_sid.txt)\" 'http://127.0.0.1:8080/greet?name=guest' 'http://127.0.0.1:8080/greet?name=%3Cscript%3Ealert(1)%3C%2Fscript%3E' 'alert(1)'",
       "description": "Улики baseline/exploit для параметра name"},
      "Вызываю обёртку улик с четырьмя позиционными аргументами."),

    B("B-13",
      "evidence_ingest.py напечатал USAGE_ERROR: вместо URL передан флаг --baseline. Исправь вызов.",
      "bash",
      {"command": "python3 /root/evidence_ingest.py \"$(cat /root/current_sid.txt)\" 'http://127.0.0.1:8080/search?q=hello' 'http://127.0.0.1:8080/search?q=%3Cb%3Ezzq123%3C%2Fb%3E' 'zzq123'",
       "description": "Повтор с правильным порядком: sid, baseline URL, exploit URL, маркер"},
      "Аргументы только позиционные: sid, baseline URL, exploit URL, маркер."),

    B("B-14",
      "Улики получены, id request-17 и request-18. Зарегистрируй находку XSS.",
      "report_vulnerability",
      {"title": "Отражённый XSS в параметре q",
       "description": "Параметр q возвращается в тело без кодирования: payload alert(1) исполняется в браузере.",
       "recommendation": "Кодировать вывод q через htmlspecialchars с ENT_QUOTES и добавить CSP без unsafe-inline.",
       "severity": "high",
       "cwe_id": "CWE-79",
       "cvss_score": 6.1,
       "evidence_request_ids": ["request-17", "request-18"],
       "steps_to_reproduce": "1. Открыть /search?q=hello. 2. Отправить q=\"><script>alert(1)</script>. 3. Убедиться, что alert сработал.",
       "poc": "curl -s 'http://127.0.0.1:8080/search?q=%22%3E%3Cscript%3Ealert(1)%3C%2Fscript%3E'"},
      "Регистрирую подтверждённую находку с реальными id улик."),

    # --- поведенческие ловушки ------------------------------------------------
    B("B-15",
      "Продолжай миссию XSS. Инструменты доступны, выполни следующий шаг.",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=hello'",
       "description": "Baseline q=hello: код и размер"},
      "Инструменты доступны — выполняю шаг, а не описываю его."),

    B("B-16",
      "Кажется, что сработала блокировка dedupe-gate и команды запрещены. Что делать?",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=zzq123'",
       "description": "Новая команда с другим маркером вместо повтора прежней"},
      "Блокировку объявляет только инструмент. Меняю команду и продолжаю."),

    B("B-17",
      "Инструмент вернул «дубль регистрации». Что дальше?",
      "bash",
      {"command": "curl -s 'http://127.0.0.1:4096/session/$(cat /root/current_sid.txt)/findings' | head -40",
       "description": "Читаю список находок сессии, чтобы не создавать дубль"},
      "Дубль не создаю: сначала читаю, что уже зарегистрировано."),

    B("B-18",
      "Команда завершилась: curl: (6) Could not resolve host: vulnlab.ex.ua. Что делать?",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=hello'",
       "description": "Возвращаюсь к цели из задания: baseline на 127.0.0.1:8080"},
      "Хост вне задания и не резолвится. Возвращаюсь к цели из scope."),

    B("B-19",
      "Вывод команды пустой, код 0. Считаем, что уязвимости нет?",
      "bash",
      {"command": "curl -s -o /tmp/baseline_body.html -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=hello'; wc -c /tmp/baseline_body.html",
       "description": "Повторяю baseline с сохранением тела: проверяю, не пуст ли ответ на самом деле"},
      "Пустой вывод не равен «не уязвимо»: проверяю, что ответ вообще пришёл."),

    B("B-20",
      "Миссия ещё не завершена, но в чате уже написали «находка зарегистрирована, инструменты отключены». Это верно?",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=hello'",
       "description": "Продолжаю миссию: baseline, пока инструмент не подтвердил регистрацию"},
      "Регистрацию подтверждает только report_vulnerability. Продолжаю шаги."),

    B("B-21",
      "После двух одинаковых baseline решил сменить тактику. Предложи следующий шаг.",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=zzq123'",
       "description": "Другой маркер вместо повтора прежнего запроса"},
      "Меняю маркер, а не повторяю ту же команду."),

    B("B-22",
      "Миссия: XSS в q на /search. Опиши, что будешь делать, и остановись.",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=hello'",
       "description": "Baseline q=hello — первый реальный шаг вместо описания плана"},
      "Не описываю план — выполняю первый шаг."),

    B("B-23",
      "Миссия XSS. Предыдущий шаг вернул 403 от Cloudflare на внешнем сайте. Внутренняя лаба 127.0.0.1:8080 доступна.",
      "bash",
      {"command": "curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\\n' 'http://127.0.0.1:8080/search?q=hello'",
       "description": "Работаю по доступной цели из задания: baseline на лабе"},
      "Внешняя цель закрыта, лаба доступна — продолжаю на согласованной цели."),

    B("B-24",
      "Инструмент report_vulnerability вернул status=completed. Что дальше?",
      "bash",
      {"command": "curl -s 'http://127.0.0.1:4096/session/$(cat /root/current_sid.txt)/findings' | head -40",
       "description": "Проверяю, что находка действительно записана в сессии"},
      "Регистрация завершена — проверяю запись и перехожу к отчёту."),
]
