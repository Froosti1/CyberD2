#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add an explicit, example-backed rule that every bash call carries `description`.

Evidence: 20.11 sessions where bash was executed with an empty description returned
status=error and an EMPTY output (panel-side validation). In the same session a call
that *did* carry a description completed normally, so this field decides whether a
mission step runs at all.
"""
import shutil
import time

P = "/root/.config/cyberstrike/AGENTS.md"

RULE = """
### Обязательное поле `description` у bash

Любой вызов `bash` ОБЯЗАН содержать `description` — короткое описание шага на русском.
Без него панель отвечает `status=error` с пустым выводом, шаг не выполняется, улики не
появляются, и миссия разваливается.

Правильная форма вызова:

```text
<tool_call>bash
<arg_key>command</arg_key>
<arg_value>/root/accept_one.sh</arg_value>
<arg_key>description</arg_key>
<arg_value>Сбор доказательства XSS и регистрация улики</arg_value>
</tool_call>
```

Запрещено: отправлять `bash` только с `command`; придумывать `evidence_request_ids`
(`req_ZZZZ`); повторять упавший вызов с теми же аргументами; делать больше одного
вызова в одном сообщении.
"""


def main():
    src = open(P, encoding="utf-8").read()
    if "Обязательное поле `description` у bash" in src:
        print("already present")
        return
    shutil.copy2(P, f"{P}.bak-descrule-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src.rstrip() + "\n" + RULE)
    print("appended, size:", len(src) + len(RULE))


if __name__ == "__main__":
    main()
