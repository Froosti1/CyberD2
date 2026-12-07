#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Починка check_contamination.py: вопросы прибора берутся из первоисточника.

Дефект. Функция bench_questions() читает JSON прибора и предполагает, что
per_task — список словарей. На деле в файле лежит dict, а элементы — строки,
поэтому `task.get("prompt")` падает с AttributeError на строке 56. Гейт
«обучение запрещено при совпадении ≥ 0.45» не выполнялся ни разу.

Лечение. Приоритет — импорт bench_clean.TASKS, где задачи лежат кортежами
(category, id, prompt, use_tools, checks). Это первоисточник, а не
промежуточный JSON. Старая ветка чтения JSON сохраняется как резерв, но с
проверкой типов, чтобы не падать на неожиданном формате.

Скрипт правит файл на месте и оставляет рядом бэкап .bak-contamfix.
"""
import io
import re
import shutil
import sys

P = "/root/check_contamination.py"
NEW_FUNC = '''def bench_questions():
    """Вопросы прибора из первоисточника: bench_clean.TASKS.

    Раньше функция читала JSON и падала на `task.get()`, потому что элементы
    списка — строки. Теперь сначала пробуем импортировать модуль прибора:
    там задачи лежат кортежами (category, id, prompt, use_tools, checks),
    и это единственный источник, который не может рассинхронизироваться.
    """
    try:
        import sys as _sys
        if "/root" not in _sys.path:
            _sys.path.insert(0, "/root")
        from bench_clean import TASKS as _TASKS
        out = []
        for _t in _TASKS:
            out.append((_t[1], str(_t[2])))
        if out:
            return out
    except Exception:
        pass

    # резерв: старый путь, но с проверкой типов вместо безусловного .get()
    path = os.path.join(BENCH_DIRS[0], "frozen_glm-4.7-flash-cyber_latest.json")
    if not os.path.exists(path):
        cands = [f for f in os.listdir(BENCH_DIRS[0]) if f.startswith("frozen_")]
        if not cands:
            raise SystemExit("нет файла прибора")
        path = os.path.join(BENCH_DIRS[0], cands[0])
    data = json.load(open(path, encoding="utf-8"))
    out = []
    per = data.get("per_task") or {}
    items = per.values() if isinstance(per, dict) else per
    for task in items:
        if isinstance(task, str):
            q = task
        elif isinstance(task, (tuple, list)):
            q = max((str(x) for x in task), key=len, default="")
        elif isinstance(task, dict):
            q = task.get("prompt") or task.get("question") or task.get("task")
        else:
            q = ""
        if q:
            tid = task.get("id") if isinstance(task, dict) else "?"
            out.append((tid or "?", str(q)))
    return out
'''


def main():
    src = io.open(P, encoding="utf-8").read()
    m = re.search(r"def bench_questions\(\):.*?(?=\ndef )", src, re.S)
    if not m:
        print("ОШИБКА: функция bench_questions не найдена")
        return 1
    shutil.copy2(P, P + ".bak-contamfix")
    patched = src[:m.start()] + NEW_FUNC + "\n" + src[m.end():]
    io.open(P, "w", encoding="utf-8").write(patched)
    print("заменено символов:", len(m.group(0)))
    print("новый размер файла:", len(patched))
    return 0


if __name__ == "__main__":
    sys.exit(main())
