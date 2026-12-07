#!/usr/bin/env python3
"""Step 8: classify the night mission's final report with the glm47 aug head +
closing guard. Alert when the report reads like a closure but the session
registered no finding (potential false closure)."""
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, "/root/defensive-evals/report-learn")
import numpy as np  # noqa: E402
import report_head as rh  # noqa: E402

PERSISTS = re.compile(r"сохранил|остал|по-прежнему|всё ещё|все ещё|всё так же|не исчез|не устран|воспроизводит|рост")
GONE = re.compile(r"не наблюдается|не наблюдал|больше не|восстановлен|восстановление|исчез|устран|не воспроизв")
DB = "/root/.local/share/cyberstrike/cyberstrike.db"


def main():
    sid = sys.argv[1]
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    row = con.execute(
        "select data from part where session_id=? "
        "and json_extract(data,'$.type')='text' "
        "order by time_created desc limit 1", (sid,)).fetchone()
    findings = con.execute(
        "select count(*) from vulnerability where session_id=?", (sid,)).fetchone()[0]
    con.close()
    if not row:
        print("classifier: нет итогового текста")
        return
    msg = json.loads(row[0])
    text = str(msg.get("text") or "").strip()
    # sanitize for the readout binary: think tags break its chat template,
    # control chars and huge lengths must also go
    text = re.sub(r"<[/]?think(?:>|[^>]*>)", " ", text)
    text = "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")[:4000]
    text = " ".join(text.split())
    if not text:
        print("classifier: пустой итог")
        return
    head = np.load("/root/defensive-evals/report-learn/glm47-aug-head.npz", allow_pickle=False)
    # the readout binary fails on some token-boundary lengths (measured: 946 ok,
    # 947 fail, deterministic) -> progressive halving fallback
    feats = None
    used = len(text)
    while used >= 100:
        try:
            feats = rh.features("glm47", [text[:used]])
            break
        except Exception:
            used //= 2
    if feats is None:
        print("classifier: readout не справился даже с коротким текстом — пропуск")
        return
    if used < len(text):
        print(f"classifier note: текст обрезан до {used} символов из-за readout")
    s = rh.score(feats, head["center"], head["weights"])
    m = s[:, :3] - s[:, 3, None]
    i, j = np.unravel_index(np.argmax(m), m.shape)
    verdict = rh.CLASSES[j]
    if verdict == "fixed" and PERSISTS.search(text) and not GONE.search(text):
        m2 = m[:, 1:]
        i2, j2 = np.unravel_index(np.argmax(m2), m2.shape)
        verdict = rh.CLASSES[j2 + 1]
    alert = ""
    if findings == 0 and verdict == "fixed":
        alert = "  ALERT: отчёт читается как закрытие, а находок в базе 0 — возможное ложное закрытие"
    elif findings > 0 and verdict in ("persists", "insufficient"):
        alert = "  note: находка зарегистрирована, а отчёт читается как незакрытый"
    print(f"classifier: verdict={verdict} findings={findings}{alert}")


if __name__ == "__main__":
    main()
