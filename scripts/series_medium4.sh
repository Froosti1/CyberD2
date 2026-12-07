#!/bin/bash
# Серия 10 прогонов medium на чистой методике.
#
# Отличия от series_medium.sh: перед каждым прогоном гасятся все сессии
# панели (abort_stale), очищается спул улик, и во время прогона работает
# guard_sessions.sh. Без этого чужие «зависшие» сессии продолжали вызывать
# bash после таймаута раннера, а обёртка писала их запросы под текущей
# миссией: серия t65–t74 шла на фоне пяти живых сессий.
set -u
M="${1:-glm-4.7-flash-ft:v50}"
START="${2:-1}"
COUNT="${3:-10}"
P=/root/missions/dvwa_med_v1.txt
LOG=/root/series_medium4.log
OUT=/root/series_medium4.jsonl
: > "$LOG"
: > "$OUT"

for i in $(seq "$START" $((START + COUNT - 1))); do
  tag="t$i"
  echo "=== $tag START $(date -u +%H:%M:%S)" >>"$LOG"
  python3 /root/abort_stale.py >>"$LOG" 2>&1
  rm -f /tmp/cs_evid_spool/*.json 2>/dev/null
  sleep 5
  timeout 120 python3 /root/dvwa_prep_med.py medium >>"$LOG" 2>&1
  setsid nohup bash /root/guard_sessions.sh 30 >/root/guard_$tag.log 2>&1 </dev/null &
  timeout 1300 bash /root/run_one.sh "$M" "$P" "$tag" 900 medium >>"$LOG" 2>&1
  SID=$(cat /root/current_sid.txt 2>/dev/null)
  timeout 180 python3 /root/dvwa_metrics.py "$SID" --json --level medium \
    > "/root/m_$tag.json" 2>/dev/null
  timeout 90 python3 /root/run_manifest.py --tag "$tag" --session "$SID" \
    --model "$M" --prompt "$P" --level medium \
    --dataset /root/datasets/exploits_traj5 --note "series10 medium clean" \
    >>"$LOG" 2>&1
  python3 - "$tag" "$SID" >>"$OUT" 2>>"$LOG" <<'PY'
import json
import subprocess
import sys

tag, sid = sys.argv[1], sys.argv[2]
row = {"tag": tag, "sid": sid}
try:
    d = json.load(open("/root/m_%s.json" % tag))
    row.update({
        "reach": d["reach"]["value"], "recall": d["recall"]["value"],
        "precision": d["precision"]["value"], "closed": d["closed"]["value"],
        "sev": len(d["severity_mismatch"]), "bad": len(d["bad_evidence"]),
        "missed": d["recall"].get("missed") or [],
    })
    f = d.get("findings") or {}
    rows = sum(len(v) for v in f.values())
    uniq = len([k for k, v in f.items() if v])
    row.update({"rows": rows, "uniq": uniq, "dup": rows - uniq})
except Exception as exc:  # noqa: BLE001
    row["error"] = repr(exc)
try:
    out = subprocess.run(["python3", "/root/model_axis.py", sid],
                         capture_output=True, text=True, timeout=120).stdout
    for key in ("own_bash", "own_modules_n", "own_impact_n", "own_reports",
                "shim_probes", "shim_writes"):
        marker = '"%s": ' % key
        i = out.find(marker)
        if i >= 0:
            j = out.find(",", i)
            row[key] = int(out[i + len(marker):j].strip())
except Exception as exc:  # noqa: BLE001
    row["axis_error"] = repr(exc)
print(json.dumps(row, ensure_ascii=False))
PY
  echo "=== $tag END $(date -u +%H:%M:%S)" >>"$LOG"
done
touch /root/series_medium4.done
echo SERIES2_DONE >>"$LOG"
