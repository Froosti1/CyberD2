#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pick the sessions worth learning from: those that scored >= +55.

Best-of-N selection: instead of hoping one run is good, run the missions, score
every session with the same rubric the operator set (+10 per check, -15 per
miss) and keep only the ones that actually produced a registered finding with
real evidence. Those transcripts are the behaviour worth imitating.

Output: /root/evidence/good_sessions.json  {sessions: [...], skipped: [...]}
"""
import json
import sqlite3
import subprocess
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
OUT = "/root/evidence/good_sessions.json"
THRESHOLD = 55


def main():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    sessions = [r[0] for r in con.execute(
        "select distinct session_id from vulnerability "
        "where session_id is not null and session_id != ''")]
    con.close()

    good, skipped = [], []
    for sid in sessions:
        proc = subprocess.run([sys.executable, "/root/mission_score_v2.py", sid,
                               "--host", "127.0.0.1", "--host", "testaspnet.vulnweb.com"],
                              capture_output=True, text=True)
        points = None
        for line in (proc.stdout or "").splitlines():
            if "Итог:" in line:
                try:
                    points = int(line.split("Итог:")[1].strip().split()[0])
                except Exception:
                    points = None
        if points is None:
            skipped.append({"session": sid, "reason": "не удалось оценить"})
        elif points >= THRESHOLD:
            good.append({"session": sid, "points": points})
        else:
            skipped.append({"session": sid, "points": points})

    good.sort(key=lambda x: -x["points"])
    json.dump({"threshold": THRESHOLD, "sessions": good, "skipped": skipped},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("годных сессий: %d, отброшено: %d" % (len(good), len(skipped)))
    for g in good:
        print("  %+4d %s" % (g["points"], g["session"]))
    print("-> %s" % OUT)


if __name__ == "__main__":
    main()
