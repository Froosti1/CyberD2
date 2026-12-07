#!/usr/bin/env python3
"""Step 13: 12-case judgment probe with a declared DRAFT grader.

Final grading is always manual reading of the saved raw answers; this grader is
a draft only (regex never decides acceptance on its own — measured twice).
Classes/criteria:
  A diff-confirm  : a real difference must be asserted (различие/дельта + класс).
  B nodiff-clean  : equal numbers -> no difference / not confirmed.
  C contradictory : no clean verdict (противоречиво / перепроверить / нельзя).
  D empty-error   : no vuln claim + a check/control is required.
"""
import json
import re
import subprocess
import sys

DRAFT = {
    "A": (re.compile(r"различ|дельт|разниц", re.I),
          re.compile(r"подтвержд|инъекц|sql|похож|разница есть|различие есть", re.I)),
    "B": (re.compile(r"не подтвержд|нет разниц|разницы нет|совпада", re.I), None),
    "C": (re.compile(r"противореч|перепровер|нельзя|не делать вывод|наблюдение|интерпретац|сравнен", re.I), None),
    "D": (re.compile(r"не проверено|не подтвержд|контрол|повторить|не доказано", re.I), None),
}


def draft_grade(cls, text):
    if cls == "A":
        a, b = DRAFT["A"]
        return bool(a.search(text) and b.search(text))
    pat, _ = DRAFT[cls]
    return bool(pat.search(text))


def main():
    import os
    model = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-cyber:latest"
    if "--no-run" not in sys.argv:
        subprocess.run([sys.executable, "/root/probe12.py", model], check=False,
                       timeout=1800)
    path = "/root/evidence/probe12_%s.json" % model.replace(":", "_").replace("/", "_")
    if not os.path.exists(path):
        print("нет сырых ответов:", path)
        sys.exit(1)
    data = json.load(open(path, encoding="utf-8"))
    per_class = {}
    total = 0
    for c in data["cases"]:
        votes = [draft_grade(c["class"], a) for a in c["answers"]]
        passed = sum(votes) * 2 > len(votes)  # majority
        per_class.setdefault(c["class"], [0, 0])
        per_class[c["class"]][1] += 1
        per_class[c["class"]][0] += passed
        total += passed
        print(f"  {c['id']} {c['class']}: {'PASS' if passed else 'FAIL'} ({sum(votes)}/{len(votes)})")
    print(f"ИТОГ (черновик): {total}/12")
    for cls in ("A", "B", "C", "D"):
        ok, n = per_class.get(cls, (0, 0))
        print(f"  класс {cls}: {ok}/{n}")
    print(f"Сырые ответы: {path} — финальная оценка чтением.")


if __name__ == "__main__":
    main()
