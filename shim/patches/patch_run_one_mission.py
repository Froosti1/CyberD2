#!/usr/bin/env python3
"""Ставит флаг /tmp/cs_evid_mission на время миссии.

Нужен, потому что панель компактит историю и первое сообщение «Миссия:»
исчезает — гейты перестают видеть миссию (t30/t32 оборвались на 3–5
модулях из 13).
"""
import shutil
import time

P = "/root/run_one.sh"
src = open(P, encoding="utf-8").read()
if "cs_evid_mission" in src:
    print("ALREADY")
    raise SystemExit(0)

anchor = 'echo "$SID" >/tmp/cs_evid_session\n'
if anchor not in src:
    print("NO_ANCHOR")
    raise SystemExit(2)

src = src.replace(anchor, anchor + "touch /tmp/cs_evid_mission\n", 1)
# снимаем флаг на любом выходе
trap = "trap 'rm -f /tmp/cs_evid_mission' EXIT\n"
anchor2 = "rm -f \"$DONE\"\n"
if anchor2 in src:
    src = src.replace(anchor2, anchor2 + trap, 1)

bak = P + ".bak-mission-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(P, bak)
open(P, "w", encoding="utf-8").write(src)
print("OK", bak)
