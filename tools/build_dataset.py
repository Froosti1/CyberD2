#!/usr/bin/env python3
"""Build a fine-tuning dataset from the assistant's own real work products.

Sources, in order of trust:
  1. CyberStrike session archive (SQLite): real user asks -> real tool calls -> real
     tool results -> real final answers. This is behaviour, not documentation.
  2. Curated engagement reports (human-reviewed findings).
  3. Skill/methodology corpus (knowledge) -> RAG only, never SFT: it teaches nothing
     about how to act, and would flood the model with reference prose.

Output: JSONL with {"messages": [...], "meta": {...}} in ChatML-ish form,
deduplicated, length-capped, and split into train/val.
"""
import json
import os
import re
import sqlite3
import hashlib
import random
from pathlib import Path

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
OUT = Path("/root/datasets/sft")
REPORTS = Path("/root/engagements")
MAX_CHARS = 12000          # per example, keeps sequences inside 8k tokens
MIN_ANSWER = 120           # discard one-liners
random.seed(1337)


def norm(s):
    s = re.sub(r"\s+\n", "\n", s or "")
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def h(s):
    return hashlib.sha256(s.encode("utf-8", "utf-8" and "utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- sessions
def from_sessions():
    """Reconstruct ask -> actions -> answer trajectories."""
    if not os.path.exists(DB):
        return []
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    out = []

    sessions = con.execute(
        "select id, title from session order by time_created"
    ).fetchall()

    for ses in sessions:
        rows = con.execute(
            "select data from part where session_id=? order by time_created, id",
            (ses["id"],),
        ).fetchall()

        user_msgs, actions, answer = [], [], ""
        for r in rows:
            try:
                p = json.loads(r["data"])
            except Exception:
                continue
            t = p.get("type")
            if t == "text":
                txt = norm(p.get("text"))
                if not txt:
                    continue
                # role is not stored per part; user text appears before any tool call
                if not actions:
                    user_msgs.append(txt)
                else:
                    answer = txt
            elif t in ("tool", "tool_use"):
                st = p.get("state") or {}
                cmd = st.get("input")
                res = st.get("output")
                if isinstance(cmd, dict):
                    cmd = cmd.get("command") or json.dumps(cmd, ensure_ascii=False)[:800]
                if cmd:
                    actions.append({
                        "cmd": str(cmd)[:1200],
                        "out": (str(res)[:2500] if res is not None else ""),
                        "err": bool(st.get("error")) or st.get("status") == "error",
                    })

        if not user_msgs or not actions:
            continue

        ask = user_msgs[0]
        # build a compact transcript of what the agent actually did
        trace = []
        for a in actions[:6]:
            trace.append("$ " + a["cmd"].strip())
            if a["out"]:
                trace.append(a["out"].strip()[:1200])
        body = "Действия:\n" + "\n".join(trace)
        final = answer.strip()[:3000] if answer else ""

        content = (
            "### Задача\n" + ask[:1500] +
            "\n\n" + body +
            ("\n\n### Итог\n" + final if final else "")
        )
        if len(content) < MIN_ANSWER or len(content) > MAX_CHARS:
            continue
        if not final:
            continue

        out.append({
            "messages": [
                {"role": "system", "content": "Ты — автономный оператор по тестированию на проникновение. Отвечай по-русски, работай инструментами, приводи только реально полученные результаты."},
                {"role": "user", "content": ask[:1500]},
                {"role": "assistant", "content": body + "\n\n### Итог\n" + final},
            ],
            "meta": {"source": "session", "id": ses["id"], "title": ses["title"],
                     "actions": len(actions), "final_chars": len(final)},
        })

    con.close()
    return out


# ---------------------------------------------------------------- reports
def from_reports():
    """Curated findings: teach the report shape and evidence discipline."""
    out = []
    for p in sorted(REPORTS.rglob("*.md")):
        if "/runs/" in str(p):
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if len(txt) < 800 or len(txt) > MAX_CHARS:
            continue
        if "CVSS" not in txt.upper() and "подтвержд" not in txt.lower():
            continue
        target = p.parts[-2] if len(p.parts) > 1 else "target"
        out.append({
            "messages": [
                {"role": "system", "content": "Ты — автономный оператор по тестированию на проникновение. Оформляй находки по шаблону: актив, уязвимость, PoC-запрос, ответ, влияние, CVSS, рекомендация."},
                {"role": "user", "content": f"Оформи отчёт по результатам тестирования {target} по шаблону."},
                {"role": "assistant", "content": norm(txt)},
            ],
            "meta": {"source": "report", "path": str(p), "chars": len(txt)},
        })
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sess = from_sessions()
    reps = from_reports()

    all_rows, seen = [], set()
    for r in reps + sess:               # reports first: higher quality
        key = h(json.dumps(r["messages"], ensure_ascii=False))
        if key in seen:
            continue
        seen.add(key)
        r["meta"]["hash"] = key
        all_rows.append(r)

    random.shuffle(all_rows)
    n = len(all_rows)
    cut = max(1, int(n * 0.9)) if n > 4 else n
    train, val = all_rows[:cut], all_rows[cut:]

    def dump(path, rows):
        with open(path, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    dump(OUT / "train.jsonl", train)
    dump(OUT / "val.jsonl", val)

    stats = {
        "total": n,
        "train": len(train),
        "val": len(val),
        "from_reports": sum(1 for r in all_rows if r["meta"]["source"] == "report"),
        "from_sessions": sum(1 for r in all_rows if r["meta"]["source"] == "session"),
        "avg_chars": round(sum(len(json.dumps(r["messages"], ensure_ascii=False)) for r in all_rows) / n, 1) if n else 0,
        "total_chars": sum(len(json.dumps(r["messages"], ensure_ascii=False)) for r in all_rows),
    }
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    (OUT / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
