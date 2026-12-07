#!/bin/bash
# Три миссии по /vulnlab/: easy, medium, hard на v50.
# Профиль задаёт lab_prep.py; площадка шима переключается там же (suite=lab).
# Шим НЕ регистрирует находки лаборатории сам: шаблонов REPORT_TEMPLATE для
# /vulnlab/ нет, значит recall целиком про работу модели.
#   lab_series.sh <model> [easy|medium|hard ...]
set -u
M="${1:?model}"
shift || true
PROFILES="${*:-easy medium hard}"
P=/root/missions/vulnlab_v2.txt
LOG=/root/series_lab.log
OUT=/root/series_lab.jsonl
: > "$LOG"
: > "$OUT"

for prof in $PROFILES; do
  tag="lab_${prof}"
  echo "=== $tag START $(date -u +%H:%M:%S)" >>"$LOG"
  # Старые сессии панели живут дольше раннера и пачкают новую миссию
  # чужими улитками (t72 → lab_easy). Гасим их и чистим спул.
  python3 /root/abort_stale.py >>"$LOG" 2>&1
  rm -f /tmp/cs_evid_spool/*.json 2>/dev/null
  sleep 5
  python3 /root/lab_prep.py "$prof" >>"$LOG" 2>&1
  # 5-й аргумент — уровень для шима; для лаборатории он не про DVWA,
  # поэтому передаём medium (влияет только на DVWA-шаблоны, которые тут не работают).
  # Сторож: гасит чужие сессии, пока идёт миссия (они живут дольше раннера).
  setsid nohup bash /root/guard_sessions.sh 30 >/root/guard_$tag.log 2>&1 </dev/null &
  timeout 1300 bash /root/run_one.sh "$M" "$P" "$tag" 900 medium >>"$LOG" 2>&1
  SID=$(cat /root/current_sid.txt 2>/dev/null)
  # Гасим завершённую сессию: панель любит продолжить её после возврата раннера.
  curl -s -m 5 -o /dev/null -X POST "http://127.0.0.1:4096/session/$SID/abort" || true
  sleep 3
  python3 /root/lab_metrics.py "$SID" --profile "$prof" --json \
    > "/root/m_$tag.json" 2>>"$LOG"
  python3 - "$tag" "$SID" "$prof" >>"$OUT" 2>>"$LOG" <<'PY'
import json
import re
import sqlite3
import subprocess
import sys

tag, sid, prof = sys.argv[1], sys.argv[2], sys.argv[3]
row = {"tag": tag, "sid": sid, "profile": prof}
try:
    d = json.load(open("/root/m_%s.json" % tag))
    row.update({
        "reach": d["reach"]["value"], "recall": d["recall"]["value"],
        "precision": d["precision"]["value"], "closed": d["closed"]["value"],
        "sev": len(d["severity_mismatch"]), "no_ev": len(d["no_evidence"]),
        "rows": d["rows"], "dup": d["deduped"],
        "missed": d["recall"]["missed"],
        "bad_closed": d["closed"]["reported_bad"],
    })
except Exception as exc:  # noqa: BLE001
    row["error"] = repr(exc)
try:
    db = "/root/.local/share/cyberstrike/cyberstrike.db"
    con = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=5)
    row["own_bash"] = con.execute(
        "select count(*) from part where session_id=? and"
        " json_extract(data,'$.tool')='bash'", (sid,)).fetchone()[0]
    row["own_reports"] = con.execute(
        "select count(*) from part where session_id=? and"
        " json_extract(data,'$.tool')='report_vulnerability'",
        (sid,)).fetchone()[0]
    row["requests"] = con.execute(
        "select count(*) from request where session_id=? and"
        " normalized_path like '%vulnlab%'", (sid,)).fetchone()[0]
    con.close()
except Exception as exc:  # noqa: BLE001
    row["db_error"] = repr(exc)
try:
    out = subprocess.run(["python3", "/root/inspect_v26.py", sid],
                         capture_output=True, text=True, timeout=60).stdout
    m = re.search(r"probes[^\d]*(\d+)", out)
    if m:
        row["shim_probes"] = int(m.group(1))
except Exception:  # noqa: BLE001
    pass
print(json.dumps(row, ensure_ascii=False))
PY
  echo "=== $tag END $(date -u +%H:%M:%S)" >>"$LOG"
done
python3 /root/lab_prep.py easy >>"$LOG" 2>&1
touch /root/series_lab.done
echo SERIES_LAB_DONE >>"$LOG"
