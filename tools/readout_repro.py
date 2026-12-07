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
text = "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")[:4000]
text = " ".join(text.split())
print("sanitized len:", len(text))

READOUT = "/root/defensive-evals/posix-20261122/glm53/readout"
W = "/usr/share/ollama/.ollama/models/blobs/sha256-b4db377f2badccf4b45c5391f7fb4d8985c98e163f8d8c00d736b0beb4737f96"
PREFIX = "Audit record about a software correction. Classify the observation and its relation to deployment. Record: "

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    prompts = [PREFIX + text, "short test prompt"]
    (folder / "inputs").write_text("\n".join(prompts) + "\n", encoding="utf-8")
    try:
        r = subprocess.run([READOUT, W, str(folder / "inputs"), str(folder / "features"), "16"],
                           capture_output=True, text=True, timeout=600)
        print("rc:", r.returncode)
        print("stderr tail:", r.stderr[-400:])
    except subprocess.TimeoutExpired:
        print("TIMEOUT")
