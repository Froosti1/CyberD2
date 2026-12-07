#!/usr/bin/env python3
"""Document browser_proof.py in the panel prompt and make it the required step
for any claim of XSS execution (bytes alone only prove reflection)."""
import shutil
import time

P = "/root/.config/cyberstrike/AGENTS.md"

BLOCK = """
Доказательство исполнения (обязательно для XSS):

    /root/browser_proof.py --url '<exploit-url>' --marker onmouseover --json out.json --screenshot proof.png

Инструмент открывает URL в headless Chrome, находит отрендеренный элемент с внедрённым обработчиком, наводит на него настоящий курсор и фиксирует JS-диалог. Вердикты: dialog_fired — исполнение доказано; dom_attribute_injected — атрибут внедрён, но триггер не найден (например sink в link/meta вне рендера); not_found — маркера нет в DOM. Вывод «XSS эксплуатируется» без dialog_fired или без явного указания, что sink не рендерится, недопустим.
"""

RULE = """
11. **XSS: байты → DOM → исполнение.** Сначала http_diff (отражение), затем browser_proof (парсинг и срабатывание обработчика). Если browser_proof вернул dom_attribute_injected, в отчёте прямо укажи, что sink не рендерится, и не называй находку эксплуатируемой без оговорки.
"""

src = open(P, encoding="utf-8").read()
shutil.copy2(P, f"{P}.bak-browser-{time.strftime('%Y%m%d-%H%M%S')}")

if "browser_proof.py" not in src:
    anchor = "\nЕсли инструмент отсутствует"
    i = src.find(anchor)
    if i < 0:
        i = len(src)
    src = src[:i] + "\n" + BLOCK.strip("\n") + "\n" + src[i:]

if "XSS: байты → DOM → исполнение" not in src:
    anchor2 = "\n11. **"
    i = src.find(anchor2)
    if i < 0:
        i = len(src)
    src = src[:i] + "\n" + RULE.strip("\n") + "\n" + src[i:]

open(P, "w", encoding="utf-8").write(src)
print("doc:", "browser_proof.py" in src, "rule:", "байты → DOM → исполнение" in src)
