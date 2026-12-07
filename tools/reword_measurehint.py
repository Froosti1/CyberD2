#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make the measure-hint conditional: register only on a proven difference.

The first version ended with "call report_vulnerability once", which is right
for a lab target where the flaw is real, but wrong on an external target where
the probe may come back negative: it would push the model into filing an
unproven finding. The hint must hand over the *command*, not the verdict.
"""
import datetime
import shutil
import sys

SHIM = "/opt/llm-shim/llm_shim.py"

OLD = ('        "id вида req_... . Аргумента --dir у скрипта нет. После успешного вывода "\n'
       '        "вызови report_vulnerability один раз, указав эти id в "\n'
       '        "evidence_request_ids.")})')

NEW = ('        "id вида req_... . Аргумента --dir у скрипта нет.\\n"\n'
       '        "Дальше решай по доказательству, а не по факту сбора: если разница "\n'
       '        "устойчива (код 500 с ошибкой СУБД, разница 1=1 / 1=2, чужие данные "\n'
       '        "без авторизации) — вызови report_vulnerability один раз с этими id. "\n'
       '        "Если разницы нет или она объясняется контентом — регистрацию не "\n'
       '        "делай, дай отрицательный итог и укажи, что именно измерено.")})')


def main():
    apply = "--apply" in sys.argv
    src = open(SHIM, encoding="utf-8").read()
    if "Дальше решай по доказательству" in src:
        print("уже переформулировано")
        return 0
    if OLD not in src:
        print("не найден старый текст подсказки")
        return 1
    out = src.replace(OLD, NEW, 1)
    if not apply:
        print("DRY RUN OK: замена применима")
        return 0
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SHIM, SHIM + ".bak-reword-" + stamp)
    open(SHIM, "w", encoding="utf-8").write(out)
    print("переформулировано, бэкап .bak-reword-%s" % stamp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
