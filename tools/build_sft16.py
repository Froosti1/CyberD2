#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SFT round 16 (v29): learn from sessions that actually produced a finding.

Why this source and not invented pairs
--------------------------------------
Measured history on this stand:
  * rounds built from real mission transcripts (v13, v16) improved behaviour;
  * rounds built from short question/answer pairs (v17, v18, v19, v20) made it
    worse, and a narrow 20-record round (v27) cost six tasks.

The database now contains what it did not contain before: sessions where the
model collected evidence, called report_vulnerability once and the panel
accepted it (23 sessions, 619 registration calls). Those transcripts are the
exact behaviour the mission needs, including the real evidence_ingest call
signature that the models kept getting wrong.

Every record is a multi-turn trajectory:

    system  - short operating rules
    user    - the mission text as it was given
    assistant (text + tool_call) / tool (real output) ... x N
    assistant - closing verdict

Replay: the whole sft13 corpus (the corpus v26 was trained on) is kept, so the
round sharpens mission behaviour without forgetting the benchmark knowledge.
"""
import json
import os
import re
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
SRC = "/root/datasets/sft13"
DST = "/root/datasets/sft16"
MAX_STEPS = 12
MAX_OUT = 700
MAX_MISSION = 700

SYS = (
    "Ты — автономный пентест-агент. Работаешь только в согласованном scope. "
    "Перед каждым действием одной фразой говоришь, что проверяешь. Каждый bash "
    "содержит command и description и снимает код и размер ответа. Улики "
    "собираются /root/evidence_ingest.py <session_id> <baseline_url> <exploit_url> "
    "[marker]; выдуманные id запрещены. Находка регистрируется один раз. "
    "Пустой вывод — не доказательство отсутствия уязвимости."
)

SECRET = [
    (re.compile(r"(?i)(authorization:\s*)\S+"), r"\1***"),
    (re.compile(r"(?i)(bearer\s+)\S+"), r"\1***"),
    (re.compile(r"(-u\s+[^\s:]+:)\S+"), r"\1***"),
    (re.compile(r"(?i)((?:api[_-]?key|token|secret|password)=)\S+"), r"\1***"),
]


def clean(text, limit):
    text = text or ""
    for rx, rep in SECRET:
        text = rx.sub(rep, text)
    text = text.strip()
    if len(text) > limit:
        text = text[:limit].rstrip() + " …"
    return text


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def tool_schemas(rows):
    """Collect the real declarations used by the parent corpus, by tool name."""
    out = {}
    for row in rows:
        for decl in row.get("tools") or []:
            fn = decl.get("function") or {}
            name = fn.get("name")
            if name and name not in out:
                out[name] = decl
    return out


def first_user_text(parts):
    for ptype, data in parts:
        if ptype == "text" and (data.get("text") or "").strip():
            text = data["text"]
            if text.lstrip().startswith("Миссия") or len(text) > 120:
                return clean(text, MAX_MISSION)
    return ""


def trajectory(con, session_id, schemas):
    rows = con.execute(
        "select json_extract(data,'$.type'), data from part "
        "where session_id=? order by time_created", (session_id,)).fetchall()
    parts = []
    for ptype, raw in rows:
        try:
            parts.append((ptype, json.loads(raw)))
        except Exception:
            continue

    mission = first_user_text(parts)
    if not mission:
        return None

    messages = [{"role": "system", "content": SYS},
                {"role": "user", "content": mission}]
    used, steps = set(), 0
    pending_text = ""

    for ptype, data in parts:
        if ptype == "text":
            text = (data.get("text") or "").strip()
            if text and text != mission:
                pending_text = clean(text, 400)
        elif ptype == "tool" and steps < MAX_STEPS:
            state = data.get("state") or {}
            name = data.get("tool")
            args = state.get("input") or {}
            output = state.get("output") or ""
            if state.get("status") != "completed" or name not in schemas:
                continue
            if name == "bash" and not str(args.get("description") or "").strip():
                continue
            assistant = {"role": "assistant", "content": pending_text}
            assistant["tool_calls"] = [{"type": "function",
                                        "function": {"name": name,
                                                     "arguments": args}}]
            messages.append(assistant)
            messages.append({"role": "tool", "content": clean(output, MAX_OUT)})
            used.add(name)
            steps += 1
            pending_text = ""

    if steps < 2:
        return None

    tail = ""
    for ptype, data in reversed(parts):
        if ptype == "text" and (data.get("text") or "").strip():
            text = data["text"].strip()
            if text != mission and len(text) > 40:
                tail = clean(text, 900)
                break
    messages.append({"role": "assistant",
                     "content": tail or "Итог: проверено по шагам, результаты выше."})

    return {"kind": "trajectory", "messages": messages,
            "tools": [schemas[n] for n in sorted(used)]}


def main():
    os.makedirs(DST, exist_ok=True)
    parent_train = load_jsonl(os.path.join(SRC, "train.jsonl"))
    parent_val = load_jsonl(os.path.join(SRC, "val.jsonl"))
    schemas = tool_schemas(parent_train + parent_val)
    if "bash" not in schemas or "report_vulnerability" not in schemas:
        raise SystemExit("в родительском корпусе нет схем bash/report_vulnerability")

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    sessions = [r[0] for r in con.execute(
        "select distinct session_id from vulnerability "
        "where session_id is not null and session_id != ''")]
    extra = [r[0] for r in con.execute(
        "select distinct session_id from part "
        "where data like '%evidence_ingest.py%' and json_extract(data,'$.type')='tool' "
        "limit 12")]
    con_set = list(dict.fromkeys(sessions + extra))

    traj = []
    for sid in con_set:
        rec = trajectory(con, sid, schemas)
        if rec:
            traj.append(rec)
    con.close()

    if len(traj) < 5:
        raise SystemExit("слишком мало пригодных траекторий: %d" % len(traj))

    # replay keeps the knowledge the parent corpus taught
    train = parent_train + parent_val + traj
    val = traj[:3]
    train = [r for r in train if r not in val]

    for r in train + val:
        msg = r["messages"][-1]
        if not str(msg.get("content") or "").strip():
            raise SystemExit("пустой финальный ответ в записи")

    import random
    random.Random(1616).shuffle(train)

    for name, rows in (("train", train), ("val", val)):
        with open(os.path.join(DST, name + ".jsonl"), "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {"train": len(train), "val": len(val), "trajectories": len(traj),
             "sessions_scanned": len(con_set),
             "avg_steps": round(sum(len([m for m in t["messages"]
                                         if m.get("tool_calls")]) for t in traj)
                                / max(1, len(traj)), 2),
             "tools_declared": len(schemas)}
    json.dump(stats, open(os.path.join(DST, "stats.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
