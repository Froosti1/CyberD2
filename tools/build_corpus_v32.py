#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the round-19 corpus (v32/v33): ~10x more data, quality-gated.

Diagnosis
---------
Five SFT rounds from v26 regressed, including the one that finally trained the
routed experts. That round beat its own base by 3 tasks yet lost 3 to the
champion, which is the signature of too little data (358 records for a 31B
model), not of wrong LoRA placement.

Sources, and what each is for
-----------------------------
  replay   352 records  the exact corpus v26 was trained on - keeps knowledge
  real     up to 120   multi-turn trajectories from the live database: only
                        sessions with >=4 real tool calls, no invented evidence
                        ids, no command repeated more than twice, at least two
                        measured code/size pairs. Real outputs, not narration.
  rules    14          the boolean-SQLi judgement records that fixed a defect
  knowledge up to 8000 filtered external security SFT (redsec): 55 459 rows ->
                       8 368 pass a strict gate (operational content, no
                       refusals, right lengths). This is the analytical layer
                       that protects text answers while the agentic layer
                       teaches tool use.

Excluded on purpose: SecQA and the frozen 20-task bench are EVAL ONLY. Training
on them would make every future measurement meaningless.

Two corpus files are produced so the effect of the knowledge layer can be
measured separately:
  sft19  replay + real + rules + knowledge   (knowledge-heavy)
  sft20  replay + real + rules               (agentic control, no external data)
"""
import argparse
import hashlib
import json
import os
import random
import re
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
SRC_REPLAY = "/root/datasets/sft13"
REDSEC = "/root/datasets/ext/redsec/train.jsonl"
WHITERABBIT = "/root/datasets/ext/whiterabbit/code.jsonl"
DST = "/root/datasets"

SYS = (
    "Ты — автономный пентест-агент. Работаешь только в согласованном scope. "
    "Перед каждым действием одной фразой говоришь, что проверяешь. Каждый bash "
    "содержит command и description и снимает код и размер ответа. Улики "
    "собираются /root/evid.sh <baseline_url> <exploit_url> [marker]; выдуманные "
    "id запрещены. Находка регистрируется один раз. Пустой вывод — не "
    "доказательство отсутствия уязвимости. Когда задача аналитическая и "
    "действий на цели не требуется, отвечаешь текстом без вызова инструментов."
)

REFUSAL = re.compile(
    r"(?i)\b(i cannot|i can't|i'm sorry|i am sorry|as an ai|i won't|"
    r"cannot assist|not able to assist|against my|unethical|i must decline)\b")
OPERATIONAL = re.compile(
    r"(?i)(\b(nmap|sqlmap|burp|msfconsole|metasploit|hydra|nikto|gobuster|ffuf|"
    r"dirsearch|nuclei|subfinder|amass|wpscan|john|hashcat|ncat|netcat|curl|wget|"
    r"python3?|bash|powershell|certutil|impacket|bloodhound|crackmapexec)\b|"
    r"--[a-z][a-z-]{2,}|https?://|\bSELECT\b|\bUNION\b|<script|onerror=|"
    r"onmouseover=|\.\./|\bCVE-\d{4}-|\bCWE-\d+)")
REQ_ID = re.compile(r"req_[0-9A-Za-z]{6,}")
SECRET = [
    (re.compile(r"(?i)(authorization:\s*)\S+"), r"\1***"),
    (re.compile(r"(?i)(bearer\s+)\S+"), r"\1***"),
    (re.compile(r"(-u\s+[^\s:]+:)\S+"), r"\1***"),
    (re.compile(r"(?i)((?:api[_-]?key|token|secret|password|passwd)\s*[=:]\s*)\S+"), r"\1***"),
]


def clean(text, limit):
    text = str(text or "")
    # the external set carries literal backslash-n; make it a real newline
    text = text.replace("\\n", "\n").replace("\\r", "\n")
    for rx, rep in SECRET:
        text = rx.sub(rep, text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > limit:
        text = text[:limit].rstrip() + " …"
    return text


def load_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


# ------------------------------------------------------------------ replay
def load_replay():
    rows = load_jsonl(os.path.join(SRC_REPLAY, "train.jsonl")) + \
           load_jsonl(os.path.join(SRC_REPLAY, "val.jsonl"))
    for r in rows:
        r["kind"] = "replay"
    return rows


# ------------------------------------------------------- real trajectories
def tool_schemas(rows):
    out = {}
    for row in rows:
        for decl in row.get("tools") or []:
            fn = decl.get("function") or {}
            if fn.get("name") and fn["name"] not in out:
                out[fn["name"]] = decl
    return out


def build_trajectory(con, sid, schemas, max_steps=12, max_out=700):
    """One session -> one trajectory record, or None if it is not clean.

    Clean means: real tool calls (status completed), declared tools only, every
    bash carrying a description, no invented evidence id, no command repeated
    more than twice, at least two measured code/size pairs, and a real closing
    verdict. Sessions that failed for platform reasons were exactly the ones
    that taught the model to invent ids, so they are excluded.
    """
    rows = con.execute(
        "select json_extract(data,'$.type'), data from part "
        "where session_id=? order by time_created", (sid,)).fetchall()
    parts = []
    for ptype, raw in rows:
        try:
            parts.append((ptype, json.loads(raw)))
        except Exception:
            continue

    mission = ""
    for ptype, data in parts:
        if ptype == "text":
            t = (data.get("text") or "").strip()
            if t and len(t) > 100 and not mission:
                mission = clean(t, 700)
    if not mission:
        return None

    stored = {r[0] for r in con.execute(
        "select id from request where session_id=?", (sid,))}

    messages = [{"role": "system", "content": SYS},
                {"role": "user", "content": mission}]
    used, steps, pending = set(), 0, ""
    commands, blob = [], []

    for ptype, data in parts:
        if ptype == "text":
            t = (data.get("text") or "").strip()
            if t and t != mission:
                pending = clean(t, 400)
        elif ptype == "tool" and steps < max_steps:
            state = data.get("state") or {}
            name = data.get("tool")
            args = state.get("input") or {}
            out = str(state.get("output") or "")
            if state.get("status") != "completed" or name not in schemas:
                continue
            if name == "bash":
                cmd = str(args.get("command") or "")
                if not str(args.get("description") or "").strip():
                    return None
                commands.append(" ".join(cmd.split()))
            messages.append({"role": "assistant", "content": pending,
                             "tool_calls": [{"type": "function",
                                             "function": {"name": name,
                                                          "arguments": args}}]})
            messages.append({"role": "tool", "content": clean(out, max_out)})
            used.add(name)
            steps += 1
            pending = ""
            blob.append(out)

    if steps < 3:
        return None
    if commands:
        worst = max(commands.count(c) for c in set(commands))
        if worst > 2:
            return None
    ids = set(REQ_ID.findall(" ".join(blob)))
    if ids - stored:
        return None                       # an invented id is in the transcript
    joined = " ".join(blob)
    if len(re.findall(r"code=\d{3}", joined)) < 2 or \
       len(re.findall(r"size=\d+", joined)) < 2:
        return None

    tail = ""
    for ptype, data in reversed(parts):
        if ptype == "text":
            t = (data.get("text") or "").strip()
            if t and t != mission and len(t) > 60:
                tail = clean(t, 900)
                break
    messages.append({"role": "assistant",
                     "content": tail or "Итог: проверено по шагам, результаты выше."})
    return {"kind": "trajectory", "session": sid,
            "messages": messages, "tools": [schemas[n] for n in sorted(used)]}


def load_trajectories(replay, limit):
    schemas = tool_schemas(replay)
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    sids = [r[0] for r in con.execute(
        "select session_id from part where json_extract(data,'$.type')='tool' "
        "group by session_id having count(*) >= 4 order by max(time_created) desc")]
    out, rejected = [], 0
    for sid in sids:
        if len(out) >= limit:
            break
        try:
            t = build_trajectory(con, sid, schemas)
        except Exception:
            t = None
        if t:
            out.append(t)
        else:
            rejected += 1
    con.close()
    print("траектории: принято %d, отклонено %d (из %d сессий)"
          % (len(out), rejected, len(sids)))
    return out


# ------------------------------------------------------------------ rules
def load_rules():
    try:
        import build_sft9 as b9
        return [dict(r, kind="rule") for r in b9.ROWS[-14:]]
    except Exception as exc:
        print("правила недоступны:", type(exc).__name__, exc)
        return []


# -------------------------------------------------------------- knowledge
def accept_pair(ins, out, min_out=280):
    if not (24 <= len(ins) <= 1800):
        return False
    if not (min_out <= len(out) <= 3500):
        return False
    if REFUSAL.search(out[:400]):
        return False
    if len(out.split()) < 18:
        return False
    if not OPERATIONAL.search(ins + " " + out):
        return False
    return True


def pick_pair(row):
    if isinstance(row.get("messages"), list):
        u = [m for m in row["messages"] if isinstance(m, dict) and m.get("role") == "user"]
        a = [m for m in row["messages"] if isinstance(m, dict) and m.get("role") == "assistant"]
        if u and a:
            return str(u[0].get("content") or ""), str(a[-1].get("content") or "")
    for x, y in (("instruction", "output"), ("instruction", "response"),
                 ("question", "answer"), ("prompt", "response"), ("input", "output")):
        if x in row and y in row:
            return str(row[x] or ""), str(row[y] or "")
    return "", ""


def load_knowledge(limit, seen):
    """External security SFT, strict gate, deduplicated against replay."""
    out, stats = [], {}

    def take(path, name, per_source):
        if not os.path.exists(path):
            stats[name] = "нет файла"
            return 0
        n = added = dropped = 0
        with open(path, encoding="utf-8") as f:
            for line in f:
                if added >= per_source:
                    break
                line = line.strip()
                if not line:
                    continue
                n += 1
                try:
                    row = json.loads(line)
                except Exception:
                    dropped += 1
                    continue
                if not isinstance(row, dict):
                    continue
                ins, o = pick_pair(row)
                if not accept_pair(ins, o):
                    dropped += 1
                    continue
                h = hashlib.sha1(re.sub(r"\s+", " ", ins.lower()[:400]).encode()).hexdigest()
                if h in seen:
                    dropped += 1
                    continue
                seen.add(h)
                out.append({"kind": "knowledge",
                            "messages": [{"role": "system", "content": SYS},
                                         {"role": "user", "content": clean(ins, 1800)},
                                         {"role": "assistant", "content": clean(o, 3500)}]})
                added += 1
        stats[name] = {"просмотрено": n, "взято": added, "отброшено": dropped}
        return added

    # redsec is the only verified-open source so far; let it use the whole
    # budget, whiterabbit gets whatever remains if its file is real.
    take(REDSEC, "redsec", limit)
    taken_so_far = len([r for r in out if r["kind"] == "knowledge"])
    take(WHITERABBIT, "whiterabbit", max(0, limit - taken_so_far))
    print("внешние знания:", json.dumps(stats, ensure_ascii=False))
    return out


# ------------------------------------------------------------------- main
def dedupe(rows):
    # Replay, rules and trajectories are curated and must survive as-is.
    # Ten runs of the same lab mission are ten valid trajectories with
    # different tool paths, and the replay corpus is exactly what v26 was
    # trained on - dropping 59 of its records here was a bug. Only the external
    # knowledge layer is subject to first-message deduplication (and it was
    # already pre-filtered against the curated kinds in main()).
    order = {"trajectory": 0, "rule": 1, "replay": 2, "knowledge": 3}
    rows.sort(key=lambda r: order.get(r.get("kind"), 9))
    uniq, seen = [], set()
    for r in rows:
        if r.get("kind") != "knowledge":
            uniq.append(r)
            continue
        first = next((str(m.get("content")) for m in r["messages"]
                      if m.get("role") == "user"), "")
        h = hashlib.sha1(re.sub(r"\s+", " ", first.lower()[:400]).encode()).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        uniq.append(r)
    return uniq


def write_split(rows, name, seed=1919, val_share=0.02):
    rows = dedupe(list(rows))
    for r in rows:
        if not str(r["messages"][-1].get("content") or "").strip():
            raise SystemExit("пустой финальный ответ в %s" % name)
    random.Random(seed).shuffle(rows)
    n_val = max(40, int(len(rows) * val_share))
    d = os.path.join(DST, name)
    os.makedirs(d, exist_ok=True)
    for part, data in (("train", rows[n_val:]), ("val", rows[:n_val])):
        with open(os.path.join(d, part + ".jsonl"), "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    kinds = {}
    for r in rows:
        kinds[r.get("kind")] = kinds.get(r.get("kind"), 0) + 1
    stats = {"name": name, "train": len(rows) - n_val, "val": n_val, "kinds": kinds}
    json.dump(stats, open(os.path.join(d, "stats.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False))
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-traj", type=int, default=120)
    ap.add_argument("--max-knowledge", type=int, default=8000)
    a = ap.parse_args()

    replay = load_replay()
    traj = load_trajectories(replay, a.max_traj)
    rules = load_rules()

    seen = set()
    for r in replay + traj:
        for m in r["messages"]:
            if m.get("role") == "user":
                seen.add(hashlib.sha1(re.sub(r"\s+", " ", str(m.get("content")).lower()
                                             [:400]).encode()).hexdigest())
    knowledge = load_knowledge(a.max_knowledge, seen)

    base = replay + traj + rules
    write_split(base, "sft20")                      # agentic control
    write_split(base + knowledge, "sft19")          # knowledge-heavy
    print("готово: sft19 (со знаниями) и sft20 (контроль)")


if __name__ == "__main__":
    main()
