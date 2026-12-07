import json
import subprocess
import sqlite3
import tempfile
from pathlib import Path

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
row = con.execute(
    "select data from part where session_id='ses_dda6706bcffeiZjwNrLJ52XjEN' "
    "and json_extract(data,'$.type')='text' order by time_created desc limit 1"
).fetchone()
con.close()
d = json.loads(row[0])
text = str(d.get("text") or "")
text = "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")
text = " ".join(text.split())

READOUT = "/root/defensive-evals/posix-20261122/glm53/readout"
W = "/usr/share/ollama/.ollama/models/blobs/sha256-b4db377f2badccf4b45c5391f7fb4d8985c98e163f8d8c00d736b0beb4737f96"
PREFIX = "Audit record about a software correction. Classify the observation and its relation to deployment. Record: "


def run(prompt):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "inputs").write_text(PREFIX + prompt + "\n", encoding="utf-8")
        r = subprocess.run([READOUT, W, str(folder / "inputs"), str(folder / "features"), "16"],
                           capture_output=True, text=True, timeout=600)
        return r.returncode


lo, hi = 0, len(text)
while hi - lo > 1:
    mid = (lo + hi) // 2
    rc = run(text[:mid])
    print(f"len={mid} rc={rc}")
    if rc == 0:
        lo = mid
    else:
        hi = mid
print("first failing length:", hi)
print("context:", repr(text[max(0, hi - 120):hi + 40]))
