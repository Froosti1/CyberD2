#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч 8b: харвестер не берёт траектории с выдуманными блокировками.

Проверка 03.12: из 18 записей ночного харвеста 7 содержали в ответах модели
«DEDUPE-GATE»/«повторена более двух раз»/«инструменты отключены» — это
собственные галлюцинации сессий s7m1/s7b2, попавшие в корпус. Обратная
связь: модель учится на своих выдумках. Фильтр отбрасывает такие записи
до записи в файл и считает их отдельно (fabricated).
"""
import hashlib
import shutil
import sys
import time

SRC = "/usr/local/sbin/harvest_replays_nightly.py"
BAD = ("DEDUPE-GATE", "Повтор команды отклонён", "повторена более двух раз",
       "блокировка 12 часов", "инструменты отключены")


def main():
    src = open(SRC, encoding="utf-8").read()
    if "FABRICATED_MARKERS" in src:
        print("уже пропатчен")
        return 0

    old = 'MAX_PER_RUN = 20'
    new = ('MAX_PER_RUN = 20\n'
           'FABRICATED_MARKERS = (' + ", ".join('"%s"' % b for b in BAD) + ')')
    if old not in src:
        print("НЕ НАЙДЕН MAX_PER_RUN")
        return 1
    src = src.replace(old, new, 1)

    old2 = '''    harvested = []
    rejected = 0
    for sid in sids[:200]:
        try:
            rec = b32.build_trajectory(con, sid, schemas)
        except Exception:
            rejected += 1
            continue
        if rec:
            rec.pop("session", None)
            harvested.append(rec)
        else:
            rejected += 1'''
    new2 = '''    harvested = []
    rejected = 0
    fabricated = 0
    for sid in sids[:200]:
        try:
            rec = b32.build_trajectory(con, sid, schemas)
        except Exception:
            rejected += 1
            continue
        if rec:
            rec.pop("session", None)
            blob = json.dumps(rec, ensure_ascii=False)
            if any(m in blob for m in FABRICATED_MARKERS):
                fabricated += 1
                rejected += 1
                continue
            harvested.append(rec)
        else:
            rejected += 1'''
    if old2 not in src:
        print("НЕ НАЙДЕН цикл сбора")
        return 1
    src = src.replace(old2, new2, 1)

    old3 = '''        fh.write(f"{state['last_run']} sessions={len(sids)} harvested={len(harvested)} "
                 f"rejected={rejected} total_on_disk={total}\\n")'''
    new3 = '''        fh.write(f"{state['last_run']} sessions={len(sids)} harvested={len(harvested)} "
                 f"rejected={rejected} fabricated={fabricated} total_on_disk={total}\\n")'''
    if old3 not in src:
        print("НЕ НАЙДЕНА строка лога")
        return 1
    src = src.replace(old3, new3, 1)

    old4 = '''    print(f"harvested={len(harvested)} rejected={rejected} "
          f"total_on_disk={total} watermark={state['watermark_ms']}")'''
    new4 = '''    print(f"harvested={len(harvested)} rejected={rejected} fabricated={fabricated} "
          f"total_on_disk={total} watermark={state['watermark_ms']}")'''
    src = src.replace(old4, new4, 1)

    bak = SRC + ".bak-fab-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
