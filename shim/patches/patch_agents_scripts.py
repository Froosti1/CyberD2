#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч AGENTS.md: скрипты проекта перестают выглядеть как имена инструментов.

Наблюдено 04.12 (s11m1): модель вызвала инструмент `browser_proof`, которого
не существует — есть скрипт /root/browser_proof.py. Панель ответила
«Model tried to call unavailable tool 'browser_proof'» и завела tool-part
`invalid`; дальше шим начал подставлять заметку про `invalid`, модель её
скопировала, и repeat_max вырос до 5.

Причина — формулировка в правилах: «затем browser_proof (парсинг и срабатывание
обработчика)» без указания, что это скрипт, запускаемый через bash.

Патч:
  1) переписывает два места, где browser_proof/http_diff названы без пути;
  2) добавляет в MISSION-CONTRACT правило: доступны только `bash` и
     `report_vulnerability`, остальные имена — это скрипты в /root,
     вызываемые через bash.
"""
import shutil
import sys
import time

SRC = "/root/.config/cyberstrike/AGENTS.md"

OLD_LINE = """**XSS: байты → DOM → исполнение.** Сначала http_diff (отражение), затем browser_proof (парсинг и срабатывание обработчика). Если browser_proof вернул dom_attribute_injected, в отчёте прямо укажи, что sink не рендерится, и не называй находку эксплуатируемой без оговорки."""

NEW_LINE = """**XSS: байты → DOM → исполнение.** Сначала отражение (скрипт `/root/http_diff.py`), затем исполнение в браузере (скрипт `/root/browser_proof.py`). Оба — скрипты, а не инструменты: запускай их через `bash`, например `bash /root/browser_proof.py --url '<exploit-url>' --marker onmouseover`. Инструментов в этой сессии только два: `bash` и `report_vulnerability`; вызов инструмента с другим именем панель отвергает. Если скрипт вернул dom_attribute_injected, в отчёте прямо укажи, что sink не рендерится, и не называй находку эксплуатируемой без оговорки."""

OLD_CONTRACT = """2. Улики собирай ТОЛЬКО командой `/root/evid.sh <baseline_url> <exploit_url> [marker]` —"""

NEW_CONTRACT = """2a. Доступны только два инструмента: `bash` и `report_vulnerability`. Любое другое имя (`browser_proof`, `http_diff`, `task`, `skill`, `invalid`) — это НЕ инструмент: либо скрипт в `/root`, который запускается через `bash`, либо несуществующее имя, которое панель отвергнет. Не вызывай инструменты с другими именами.
2. Улики собирай ТОЛЬКО командой `/root/evid.sh <baseline_url> <exploit_url> [marker]` —"""


def main():
    src = open(SRC, encoding="utf-8").read()
    if "Доступны только два инструмента" in src:
        print("уже пропатчен")
        return 0
    if OLD_LINE not in src:
        print("НЕ НАЙДЕНА строка про XSS/DOM")
        return 1
    if OLD_CONTRACT not in src:
        print("НЕ НАЙДЕН MISSION-CONTRACT п.2")
        return 1
    src = src.replace(OLD_LINE, NEW_LINE, 1)
    src = src.replace(OLD_CONTRACT, NEW_CONTRACT, 1)
    bak = SRC + ".bak-scripts-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    print("размер:", len(src), "байт")
    return 0


if __name__ == "__main__":
    sys.exit(main())
