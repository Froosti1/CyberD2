#!/usr/bin/env python3
"""Document http_diff / payload_lab in the panel system prompt and make
http_diff the required path for any reflection verdict."""
import shutil
import time

P = "/root/.config/cyberstrike/AGENTS.md"

BLOCK = """
Детерминированные помощники (обязательны при проверке отражений и сборке payload):

    /root/http_diff.py --baseline URL --exploit URL --marker onmouseover --json out.json --save-prefix evidence/name
    /root/payload_lab.py list --context html_attr_double
    /root/payload_lab.py build --context html_attr_double --marker zzq123 --mode url
    /root/payload_lab.py check --url 'https://host/?p=11%22%20onmouseover%3D%22alert(1)%22'

http_diff сам снимает baseline и exploit с no-cache заголовками, печатает verdict, коды, размеры, дельту, строку sink, признак двойного кодирования и подозрение на кэш. Вывод «не уязвимо» без его прогона или без положительного контроля недопустим.
"""

RULE = """
10. **Вердикт по отражению — только через `http_diff`.** Он снимает baseline и exploit, считает дельту и маркер, ловит двойное кодирование и кэш. Ручные curl-простыни допустимы лишь как дополнение. Нет положительного контроля — вердикт «не проверено», не «не уязвимо».
"""

src = open(P, encoding="utf-8").read()
shutil.copy2(P, f"{P}.bak-tools-{time.strftime('%Y%m%d-%H%M%S')}")

if "http_diff.py" not in src:
    anchor = "\nЕсли инструмент отсутствует"
    i = src.find(anchor)
    if i < 0:
        raise SystemExit("anchor for helpers not found")
    src = src[:i] + "\n" + BLOCK.strip("\n") + "\n" + src[i:]

if "Вердикт по отражению" not in src:
    anchor2 = "9. **Команды — только аргументом tool_call.**"
    i = src.find(anchor2)
    if i < 0:
        raise SystemExit("anchor for rule not found")
    j = src.find("\n\n", i)
    if j < 0:
        j = len(src)
    src = src[:j] + "\n" + RULE.strip("\n") + src[j:]

open(P, "w", encoding="utf-8").write(src)
print("helpers:", "http_diff.py" in src, "rule:", "Вердикт по отражению" in src)
