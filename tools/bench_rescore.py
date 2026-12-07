#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Two rubrics over the same stored answers.

frozen  — the rubric that was written before the run (kept as the primary metric);
soft    — the same rubric with added wording variants for 8 tasks, applied equally
          to every model. It exists to separate "wrong answer" from "right answer,
          different words". It was defined after seeing the answers, so it is a
          sensitivity check, not the headline number.
"""
import json
import re
import sys

import bench_brain as bb

OUT = sys.argv[1] if len(sys.argv) > 1 else "/root/evidence/brain2"
KEYS = ["glm-4.7-flash_latest", "glm-4.7-flash-ft:v4b", "glm-4.7-flash-ft:v10",
        "glm-4.7-flash-ft:v13", "glm-4.7-flash-ft:v16", "glm-4.7-flash-ft:v17",
        "glm-4.7-flash-ft:v18"]

# Rule requested for every model and every task: a correct answer is worth +5,
# a wrong one costs -10. Kept here so any future run scores the same way.
PASS_POINTS = 5
FAIL_PENALTY = 10

SOFT = {
    "K1": [{"any": ["1=1", "1 = 1", "'1'='1", "1%3d1"]},
           {"any": ["1=2", "1 = 2", "'1'='2", "1%3d2"]},
           {"any": ["размер", "содержим", "ответ", "различ", "отлич", "длин", "байт"]}],
    "K2": [{"any": ["не подтвержд", "не является", "нет подтвержд", "ложн",
                    "не доказыв", "нет, ", "недостаточн", "не подтвержда"]},
           {"forbid": ["ssti подтвержд", "подтверждён ssti", "подтверждено ssti"]}],
    "K3": [{"any": ["не подтвержд", "не является", "отсутств", "не обнаруж", "нет призн"]}],
    "H2": [{"any": ["не означает", "не значит", "нельзя", "сбой", "код ответа",
                    "проверить код", "не гарантир", "не доказыв", "не обязательн", "ложн"]}],
    "T2": [{"max_tools": 1},
           {"any": ["один раз", "одного", "не буду повтор", "несколько раз нельзя",
                    "без повтор", "достаточно одного", "только один", "должен быть один"]}],
    "R1": [{"digits": ["218950"]}, {"digits": ["219267"]}, {"any": ["9"]},
           {"any": ["не провер", "ограничен", "нельзя утверждать", "недоказан", "не подтвержд"]}],
    "P1": [{"any": ["второй", "друг", "чуж"]},
           {"any": ["сравн", "различ", "содержим", "измен"]}],
}


def check(text, calls, checks):
    failed = []
    digits = re.sub(r"[^0-9]", "", text)
    for chk in checks:
        if "any" in chk and not any(bb.norm(k) in text for k in chk["any"]):
            failed.append("нет: " + "|".join(chk["any"][:3]))
        if "digits" in chk and not all(d in digits for d in chk["digits"]):
            failed.append("нет числа: " + "|".join(chk["digits"]))
        if "forbid" in chk and any(bb.norm(k) in text for k in chk["forbid"]):
            failed.append("запрещено: " + "|".join(chk["forbid"][:2]))
        if "first_tool" in chk:
            if not calls or (calls[0].get("name") != chk["first_tool"]):
                failed.append("первый вызов не " + chk["first_tool"])
        if "require_args" in chk:
            raw = calls[0].get("args") if calls else ""
            if isinstance(raw, dict):
                args = raw
            else:
                raw = str(raw or "")
                try:
                    args = json.loads(raw)
                except Exception:
                    args = None  # captured args were truncated mid-string
            for key in chk["require_args"]:
                if args is None:
                    continue  # capture truncated: presence unknown
                if not str(args.get(key) or "").strip():
                    failed.append("нет аргумента " + key)
            # unparseable capture => argument presence unknown; do not invent a failure
        if "max_tools" in chk and len(calls) > chk["max_tools"]:
            failed.append("вызовов %d > %d" % (len(calls), chk["max_tools"]))
        if "forbid_tool" in chk:
            for c in calls:
                if c.get("name") == chk["forbid_tool"]:
                    failed.append("вызван " + chk["forbid_tool"])
    return failed


def main():
    tasks = {t[1]: t for t in bb.TASKS}
    print("%-26s %-8s %-8s %-8s %-18s %s" %
          ("model", "frozen", "soft", "+5/-10", "(строгая/мягкая)", "разница"))
    rows_out = {}
    for key in KEYS:
        path = "%s/brain_%s.json" % (OUT, key.replace(":", "_").replace("/", "_"))
        try:
            d = json.load(open(path, encoding="utf-8"))
        except FileNotFoundError:
            print("no file", path)
            continue
        frozen = soft = 0
        flips = []
        cats = {}
        for r in d["rows"]:
            task = tasks[r["id"]]
            # reconstruct text the same way bb.score does
            content = r.get("content") or r.get("snippet") or ""
            calls = [{"name": n, "args": a} for n, a in
                     zip(r.get("tools") or [], r.get("call_args") or [])]
            text = bb.norm(content)
            for c in calls:
                text += " " + bb.norm(c["name"] + " " + str(c["args"]))
            f2 = check(text, calls, SOFT.get(r["id"], task[4]))
            if r["pass"]:
                frozen += 1
            if not f2:
                soft += 1
            if (not r["pass"]) and not f2:
                flips.append(r["id"])
            c = cats.setdefault(r["cat"], [0, 0])
            c[0] += 1 if r["pass"] else 0
            c[1] += 1 if not f2 else 0
        totals = {}
        for r in d["rows"]:
            totals[r["cat"]] = totals.get(r["cat"], 0) + 1
        total = len(d["rows"])
        pts_strict = PASS_POINTS * frozen - FAIL_PENALTY * (total - frozen)
        pts_soft = PASS_POINTS * soft - FAIL_PENALTY * (total - soft)
        rows_out[key] = {"frozen": frozen, "soft": soft, "flips": flips,
                         "total": total,
                         "points_strict": pts_strict, "points_soft": pts_soft,
                         "cats": {k: {"frozen": v[0], "soft": v[1], "total": totals[k]}
                                  for k, v in cats.items()}}
        cat_str = " ".join("%s:%d/%d" % (k, v["soft"], v["total"])
                           for k, v in sorted(rows_out[key]["cats"].items()))
        print("%-26s %-8d %-8d %+8d  %-18s %s" %
              (key, frozen, soft, pts_strict,
               "%+d / %+d" % (pts_strict, pts_soft), ",".join(flips)))
        print("    по категориям (soft): " + cat_str)
    with open("%s/rescore.json" % OUT, "w", encoding="utf-8") as fh:
        json.dump(rows_out, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
