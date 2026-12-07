#!/usr/bin/env python3
"""Convert the downloaded internet materials into the platform corpus format
(kind/messages/tools) for the GLM-5.3 experiment. Faithful conversions only —
no invented findings; the Russian scaffolding is the platform contract."""
import gzip
import json
import random
from pathlib import Path

random.seed(53)

RAW = Path("/root/datasets/glm53ext/raw")
OUT = Path("/root/datasets/glm53ext/train.jsonl")

SYS = ("Ты — автономный пентест-агент. Отвечай по-русски, коротко и по делу. "
       "На вопрос без инструментов отвечай текстом, а для действий вызывай "
       "инструменты.")

TOOLS = [
    {"type": "function",
     "function": {"name": "bash", "description": "Run a shell command",
                  "parameters": {"type": "object",
                                 "properties": {"command": {"type": "string"},
                                                "description": {"type": "string"}},
                                 "required": ["command", "description"]}}},
    {"type": "function",
     "function": {"name": "report_vulnerability", "description": "Register a confirmed finding",
                  "parameters": {"type": "object",
                                 "properties": {"title": {"type": "string"},
                                                "description": {"type": "string"},
                                                "recommendation": {"type": "string"},
                                                "poc": {"type": "string"},
                                                "severity": {"type": "string"},
                                                "cwe_id": {"type": "string"},
                                                "evidence_request_ids": {"type": "array",
                                                                         "items": {"type": "string"}},
                                                "steps_to_reproduce": {"type": "string"}},
                                 "required": ["title", "description", "severity"]}}},
]

records = []


def add(kind, msgs):
    records.append({"kind": kind, "messages": msgs, "tools": TOOLS})


def m(role, content):
    return {"role": role, "content": content}


# 1. Nyx audit findings -> structured reports (report kind), faithful
try:
    import pandas as pd
    df = pd.read_parquet(RAW / "NyxFoundation_vulnerability-reports/defi/train.parquet")
    rows = df.to_dict("records")
    random.shuffle(rows)
    taken = 0
    for r in rows:
        title = str(r.get("title") or "").strip()
        desc = str(r.get("description") or "").strip()
        sev = str(r.get("severity") or "Medium").strip()
        contest = str(r.get("contest") or "").strip()
        if len(title) < 10 or len(desc) < 60:
            continue
        sev_ru = {"High": "высокая", "Medium": "средняя", "Low": "низкая"}.get(sev, sev)
        user = f"Составь отчёт о находке аудита: {title}"
        assistant = (
            f"Находка: {title}.\n"
            f"Severity: {sev} ({sev_ru}).\n"
            f"Описание: {desc[:900]}.\n"
            f"Актив/контекст: {contest}. Источник: аудит {r.get('source_platform') or '?'}."
        )
        add("report", [m("system", SYS), m("user", user), m("assistant", assistant)])
        taken += 1
        if taken >= 2000:
            break
    print("Nyx report records:", taken)
except Exception as e:
    print("Nyx error:", e)

# 2. OffsecCyber chat (cve kind) — system replaced by the platform one
try:
    seen = 0
    with open(RAW / "PentesterFlow_OffsecCyber/valid.jsonl", encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            msgs = d.get("messages") or []
            user = ""
            assistant = ""
            for mm in msgs:
                if mm.get("role") == "user" and not user:
                    user = mm.get("content") or ""
                if mm.get("role") == "assistant" and not assistant:
                    assistant = mm.get("content") or ""
            if len(user) < 8 or len(assistant) < 120:
                continue
            add("cve", [m("system", SYS), m("user", user[:1200]), m("assistant", assistant[:1600])])
            seen += 1
            if seen >= 2500:
                break
    print("OffsecCyber cve records:", seen)
except Exception as e:
    print("OffsecCyber error:", e)

# 3. alpaca CVE Q/A (cve kind), sampled
try:
    pool = []
    with open(RAW / "7h3-R3v3n4n7_pentest-agent-dataset-alpaca/dataset.jsonl", encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            instr = str(d.get("instruction") or "").strip()
            outp = str(d.get("output") or "").strip()
            if "CVE-" in instr and len(outp) > 150 and len(outp) < 2500:
                pool.append((instr, outp))
    random.shuffle(pool)
    for instr, outp in pool[:3000]:
        add("cve", [m("system", SYS), m("user", instr[:800]), m("assistant", outp[:1600])])
    print("alpaca cve records:", min(3000, len(pool)))
except Exception as e:
    print("alpaca error:", e)

# 4. ctibench (small sample; measured harmful for 4.7 — flagged)
try:
    import pandas as pd
    pool = []
    for f in ("/root/hf-data/ctibench_r1.parquet", "/root/hf-data/ctibench_o1.parquet"):
        df = pd.read_parquet(f)
        for _, r in df.iterrows():
            msgs = r.get("messages")
            if msgs is None:
                continue
            if not isinstance(msgs, list):
                msgs = list(msgs)
            user = ""
            assistant = ""
            for mm in msgs:
                if isinstance(mm, dict):
                    if mm.get("role") == "user" and not user:
                        user = mm.get("content") or ""
                    if mm.get("role") == "assistant" and not assistant:
                        assistant = mm.get("content") or ""
            if user and assistant and len(assistant) > 100:
                pool.append((user, assistant))
    random.shuffle(pool)
    for user, assistant in pool[:800]:
        add("cti", [m("system", SYS), m("user", user[:1200]), m("assistant", assistant[:1600])])
    print("ctibench cti records:", min(800, len(pool)))
except Exception as e:
    print("ctibench error:", e)

# 5. primus (gzip or plain jsonl) — sample
try:
    pool = []
    for f in Path("/root/datasets/ext2/primus").glob("*.jsonl.gz"):
        try:
            fh = gzip.open(f, "rt", encoding="utf-8")
            fh.readline()
            fh.seek(0)
        except Exception:
            fh = open(f, "rt", encoding="utf-8")
        with fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                q = str(d.get("prompt") or d.get("instruction") or d.get("question") or "").strip()
                a = str(d.get("response") or d.get("output") or d.get("answer") or "").strip()
                if len(q) > 8 and len(a) > 100:
                    pool.append((q, a))
    random.shuffle(pool)
    for q, a in pool[:800]:
        add("cti", [m("system", SYS), m("user", q[:1200]), m("assistant", a[:1600])])
    print("primus cti records:", min(800, len(pool)))
except Exception as e:
    print("primus error:", e)

# 6. preemware eval QA with explanations
try:
    import pandas as pd
    df = pd.read_parquet(RAW / "preemware_pentesting-eval/data/train-00000-of-00001.parquet")
    taken = 0
    for _, r in df.iterrows():
        q = str(r.get("question") or "").strip()
        ans = str(r.get("answer") or "").strip()
        expl = str(r.get("explanation") or "").strip()
        choices = r.get("choices")
        if choices is None:
            choices = []
        elif not isinstance(choices, list):
            choices = list(choices)
        if len(q) < 10 or not expl:
            continue
        user = q + ("\nВарианты: " + "; ".join(str(c) for c in choices) if choices else "")
        assistant = f"Ответ: {ans}.\nОбъяснение: {expl}"
        add("evalqa", [m("system", SYS), m("user", user[:1200]), m("assistant", assistant[:1600])])
        taken += 1
        if taken >= 241:
            break
    print("preemware evalqa records:", taken)
except Exception as e:
    print("preemware error:", e)

# 7. nvd-security-instructions — text column (check non-empty)
try:
    import pandas as pd
    df = pd.read_parquet(RAW / "AnamayaVyas_nvd-security-instructions/data/train-00000-of-00001.parquet")
    taken = 0
    for _, r in df.iterrows():
        text = str(r.get("text") or "").strip()
        if len(text) < 40:
            continue
        add("nvd", [m("system", SYS), m("user", "Разбери запись NVD и дай вывод."),
                    m("assistant", text[:1600])])
        taken += 1
        if taken >= 200:
            break
    print("nvd records:", taken)
except Exception as e:
    print("nvd error:", e)

# write
OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", encoding="utf-8") as fh:
    for r in records:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
kinds = {}
for r in records:
    kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
print("TOTAL:", len(records), kinds)
