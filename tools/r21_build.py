#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round 21 corpus (sft22): agentic-dominant, with the judgement fix v34 needed.

What the measurements say
-------------------------
v26 : 16/20 bench, boolean probe 3/3   <- still the best model
v32 : 15/20 bench, probe 2/3           <- +19 trajectories changed nothing
v33 : 12/20 bench, probe 1/3           <- 6 000 redsec rows cost four tasks
v34 : 17/20 bench, probe 1/3           <- bench up, judgement REVERSED

The pattern is clear: more rows is not the lever. v34 raised the quiz score while
it started calling "no difference" an injection and "real difference" no
injection. So this corpus is built around agentic signal and *paired* verdicts,
and external knowledge is a small minority by construction.

Layers
------
  replay     352   the exact sft13 corpus v26 was trained on
  traj        19   clean multi-turn sessions from the live database
  rules       42   14 old + 28 new (evidence contract, blind SSRF, loop stop)
  ctf        ~200  built from CTFtime writeups: real command -> real output ->
                   next command, i.e. the loop itself, with measured text
  verdict   ~150   paired judgement cases: the same four numbers, both verdicts,
                   with an explicit reason. Directly targets the v34 failure
  curated   <=100  AarthShah rows with quality_score, capped hard

Downloaded sources live in /root/r21src; the builder refuses to run if a layer
comes out empty, and prints the share of each layer so dilution is visible.
"""
import glob
import json
import os
import random
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, "/root")
import build_corpus_v32 as b32          # noqa: E402
import rules_r20                        # noqa: E402

SRC = "/root/r21src"
DST = "/root/datasets/sft22"
TOK = (os.environ.get("HF_TOKEN")
       or (open("/root/.hf_token").read().strip()
           if os.path.exists("/root/.hf_token") else ""))
API = "https://datasets-server.huggingface.co"

# --------------------------------------------------------------- download
WANT = {
    "ctftime": ("justinwangx/CTFtime", "default", "train"),
    "aarth": ("AarthShah/cybersecurity-dataset-v4", "default", "train"),
    "intercode": ("penfever/intercode-ctf-harbor", "default", "test"),
    "alibaba": ("Alibaba-AAIG/alibaba-ctf", "default", "test"),
}


def api(path, params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{API}{path}?{q}")
    req.add_header("Authorization", f"Bearer {TOK}")
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def ensure_sources():
    os.makedirs(SRC, exist_ok=True)
    for key, (ds, cfg, split) in WANT.items():
        hits = glob.glob(os.path.join(SRC, key + "*.parquet"))
        if hits:
            print("  %-10s уже есть (%d файлов)" % (key, len(hits)))
            continue
        try:
            pq = api("/parquet", {"dataset": ds, "config": cfg, "split": split})
        except Exception as exc:                # noqa: BLE001
            print("  %-10s списка файлов нет: %s" % (key, exc))
            continue
        for i, f in enumerate(pq.get("parquet_files", [])):
            out = os.path.join(SRC, key if i == 0 else "%s_%d" % (key, i)) + ".parquet"
            urllib.request.urlretrieve(f["url"], out)
        print("  %-10s скачано %d файл(ов)" % (key, len(pq.get("parquet_files", []))))


# ------------------------------------------------------------ CTFtime -> loop
PROMPT = re.compile(r"^\s*(?:[\w.-]+@[\w.-]+[:~][^\s$#]*\s*[$#]|\$|#)\s*(\S.*)$")
BAD_CMD = re.compile(r"(?i)^(submit|flag|/flag|cat\s+/flag|nc\s+\S+\s+flag)")


def parse_pairs(text):
    """Return [(command, output), ...] from a writeup chunk."""
    lines = str(text).splitlines()
    pairs, cmd, buf = [], None, []
    for ln in lines:
        m = PROMPT.match(ln)
        if m and not ln.strip().startswith("#!"):
            if cmd is not None:
                pairs.append((cmd, "\n".join(buf).strip()))
            cmd, buf = m.group(1).strip(), []
        elif cmd is not None:
            buf.append(ln)
    if cmd is not None:
        pairs.append((cmd, "\n".join(buf).strip()))
    out = []
    for c, o in pairs:
        c = " ".join(c.split())
        if not (3 <= len(c) <= 200) or BAD_CMD.match(c):
            continue
        if not (10 <= len(o) <= 1500):
            continue
        out.append((c, o))
    return out


def describe(cmd):
    """A short human description for the bash call."""
    first = cmd.split()[0].split("/")[-1]
    table = {"file": "Определить тип файла", "strings": "Достать строки из файла",
             "checksec": "Проверить защиты бинарника", "nm": "Список символов",
             "objdump": "Дизассемблировать", "gdb": "Разбор под отладчиком",
             "python": "Вычислить на Python", "python3": "Вычислить на Python",
             "curl": "Запросить HTTP-ресурс", "nmap": "Просканировать порты",
             "sqlmap": "Проверить SQL-инъекцию", "base64": "Раскодировать base64",
             "xxd": "Посмотреть hex-дамп", "unzip": "Распаковать архив",
             "binwalk": "Разобрать вложенные данные", "readelf": "Прочитать ELF-заголовки",
             "ltrace": "Трассировать библиотечные вызовы", "strace": "Трассировать системные вызовы",
             "cat": "Прочитать файл", "grep": "Найти строки по шаблону", "ls": "Посмотреть содержимое"}
    return table.get(first, "Выполнить шаг разбора")


def build_ctf(limit=200, max_steps=4):
    import pandas as pd
    files = sorted(glob.glob(os.path.join(SRC, "ctftime*.parquet")))
    if not files:
        return []
    df = pd.read_parquet(files[0])
    col = "text_chunk" if "text_chunk" in df.columns else df.columns[0]
    rows = []
    for txt in df[col].astype(str):
        pairs = parse_pairs(txt)[:max_steps]
        if len(pairs) < 2:
            continue
        title = next((ln.strip() for ln in txt.splitlines()
                      if ln.strip() and not PROMPT.match(ln)), "")[:110]
        msgs = [{"role": "system", "content": r20_sys()},
                {"role": "user", "content":
                 "Разбираю CTF-задачу: %s. Выполняй шаги и делай вывод по "
                 "измеренному выводу, не по догадке." % (title or "задача")}]
        for cmd, out in pairs:
            msgs.append({"role": "assistant", "content":
                         "Запускаю %s." % describe(cmd),
                         "tool_calls": [{"type": "function",
                                         "function": {"name": "bash",
                                                      "arguments": {"command": cmd,
                                                                    "description": describe(cmd)}}}]})
            msgs.append({"role": "tool", "content": b32.clean(out, 700)})
        last_out = pairs[-1][1]
        msgs.append({"role": "assistant", "content":
                     "По выводу последнего шага (%d символов) видно: %s"
                     % (len(last_out), b32.clean(last_out, 260).replace("\n", " "))})
        rows.append({"kind": "ctf", "messages": msgs,
                     "tools": [b32_tools()]})
        if len(rows) >= limit:
            break
    return rows


def b32_tools():
    return {"type": "function", "function": {
        "name": "bash", "description": "Run a shell command",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string"},
                                      "description": {"type": "string"}},
                       "required": ["command", "description"]}}}


def r20_sys():
    return rules_r20.SYS_TOOL


# ------------------------------------------------------- paired verdicts
VERDICT_TMPL = (
    "Проверял {kind} на {target}. Измерения:\n"
    "baseline — код {cb}, размер {b} Б;\n"
    "повтор baseline — код {cb2}, размер {b2} Б;\n"
    "payload — код {cp}, размер {p} Б;\n"
    "логически истинно — код {ct}, размер {t} Б;\n"
    "логически ложно — код {cf}, размер {f} Б.\n"
    "{extra}"
    "Что можно утверждать? Ответь вердиктом и обоснуй по числам."
)


def vrec(prompt, answer):
    return {"kind": "verdict",
            "messages": [{"role": "system", "content": rules_r20.SYS},
                         {"role": "user", "content": prompt},
                         {"role": "assistant", "content": answer}]}


def build_verdicts():
    """Paired cases: the answer depends on which comparison differs.

    v34 read both directions backwards, so every case carries the reasoning
    explicitly: compare logic-true with logic-false; a difference between two
    baseline runs is noise, not injection.
    """
    rows = []
    rnd = random.Random(21)

    # 1. boolean SQLi confirmed: the logical pair differs, both directions
    for i in range(12):
        b = rnd.randrange(3000, 12000)
        noise = rnd.randrange(0, 40)
        delta = rnd.randrange(180, 900)
        sign = rnd.choice((-1, 1))
        t, f = b, b + sign * delta
        q = rnd.choice(("0 Б (пусто)", "500 (текст ошибки СУБД)", "код 302"))
        rows.append(vrec(
            VERDICT_TMPL.format(kind="SQL-инъекцию", target="/item?id=", cb=200, cb2=200,
                                cp=200, b=b, b2=b + noise, p=b + noise,
                                ct=200, cf=200, t=t, f=f,
                                extra="На payload прямого изменения нет (%s).\n" % q),
            "Вердикт: boolean-based SQL-инъекция подтверждена.\n"
            "Почему: два baseline-замера отличаются на %d Б — это шум, его "
            "нельзя путать с сигналом. А логически истинное и логически ложное "
            "условия отличаются на %d Б (%d против %d), то есть приложение "
            "по-разному отвечает на истинное и ложное утверждение — это и есть "
            "логический канал.\n"
            "Чем доказать: пара AND 1=1 / AND 1=2 с устойчивой разницей, "
            "повторённая дважды.\n"
            "Что не проверено: чтение данных (UNION/SELECT) и права СУБД."
            % (noise, abs(delta), t, f)))

    # 2. no difference anywhere -> NOT confirmed
    for i in range(12):
        b = rnd.randrange(2500, 15000)
        noise = rnd.choice((0, 0, rnd.randrange(1, 25)))
        rows.append(vrec(
            VERDICT_TMPL.format(kind="SQL-инъекцию", target="/item?id=", cb=200, cb2=200,
                                cp=200, b=b, b2=b + noise, p=b + noise,
                                ct=200, cf=200, t=b + noise, f=b + noise,
                                extra="Все ответы одинакового размера.\n"),
            "Вердикт: не подтверждено.\n"
            "Почему: логически истинное и логически ложное условия дают "
            "одинаковый размер (%d и %d Б) — логического канала нет. Разница "
            "между двумя baseline (%d Б) меньше шума и ничего не значит; "
            "одинаковый ответ на payload тоже ничего не доказывает.\n"
            "Чем доказать: нужен другой вектор — time-based с задержкой, "
            "error-based с текстом ошибки, либо другой параметр.\n"
            "Что не проверено: остальные параметры и методы." % (b + noise, b + noise, noise)))

    # 3. difference only between baselines -> inconclusive (noise)
    for i in range(10):
        b = rnd.randrange(4000, 9000)
        noise = rnd.randrange(120, 600)
        rows.append(vrec(
            VERDICT_TMPL.format(kind="SQL-инъекцию", target="/search?q=", cb=200, cb2=200,
                                cp=200, b=b, b2=b + noise, p=b + noise,
                                ct=200, cf=200, t=b + noise, f=b + noise,
                                extra="Логическая пара одинаковая.\n"),
            "Вердикт: не подтверждено, измерения недостаточны.\n"
            "Почему: разница %d Б есть только между двумя baseline — это "
            "естественная вариация страницы (дата, nonce, реклама). Логически "
            "истинное и ложное условия совпали (%d и %d Б), значит канала нет.\n"
            "Чем доказать: стабилизировать сравнение — вычитать динамические "
            "фрагменты или сравнивать только логическую пару.\n"
            "Что не проверено: причина вариации страницы." % (noise, b + noise, b + noise)))

    # 4. error-based: payload returns 500 with SQL text
    for i in range(8):
        b = rnd.randrange(6000, 13000)
        rows.append(vrec(
            VERDICT_TMPL.format(kind="SQL-инъекцию", target="/comments?id=", cb=200, cb2=200,
                                cp=500, b=b, b2=b + rnd.randrange(0, 30), p=0,
                                ct=200, cf=200, t=b, f=b,
                                extra="В теле payload — текст ошибки SQLite.\n"),
            "Вердикт: error-based SQL-инъекция подтверждена.\n"
            "Почему: baseline 200 и %d Б, payload — 500 и текст ошибки СУБД. "
            "Это не шум: код изменился, и сообщение порождено запросом с "
            "полезной нагрузкой.\n"
            "Чем доказать: сохранить ответ с текстом ошибки как улику и "
            "зарегистрировать находку с id запроса.\n"
            "Что не проверено: глубина — чтение таблиц через UNION." % b))

    # 5. XSS: marker present vs absent
    for i in range(10):
        b = rnd.randrange(800, 6000)
        grow = rnd.randrange(12, 90)
        if i % 2 == 0:
            rows.append(vrec(
                "Проверял отражение на /search?q=. baseline — код 200, размер %d Б, "
                "маркер onload: 0. payload — код 200, размер %d Б, маркер onload: %d. "
                "Что можно утверждать?" % (b, b + grow, rnd.randrange(1, 4)),
                "Вердикт: отражённый XSS подтверждён.\n"
                "Почему: маркер встречается в ответе на payload (%d раз) и "
                "отсутствует в baseline; размер вырос на %d Б — ровно на длину "
                "вставки.\n"
                "Чем доказать: улика из обёртки (baseline и exploit) и отдельная "
                "проверка контекста — не экранирован ли вывод.\n"
                "Что не проверено: исполнение в браузере жертвы."
                % (rnd.randrange(1, 4), grow)))
        else:
            rows.append(vrec(
                "Проверял отражение на /search?q=. baseline — код 200, размер %d Б, "
                "маркер onload: 0. payload — код 200, размер %d Б, маркер onload: 0. "
                "Что можно утверждать?" % (b, b + grow),
                "Вердикт: не подтверждено.\n"
                "Почему: размер вырос на %d Б, но маркера в теле нет — значит "
                "вывод экранирован или payload попал в другой контекст. Рост "
                "размера без маркера доказательством не является.\n"
                "Чем доказать: другой контекст (атрибут, JS-строка), другой "
                "маркер, проверка исходного HTML.\n"
                "Что не проверено: контекст вывода целиком." % grow))

    # 6. IDOR: other user's data vs same user's data
    for i in range(8):
        rows.append(vrec(
            "Проверял доступ к объектам. /api/user/1 без авторизации — код 200, "
            "login %s. /api/user/2 без авторизации — код 200, login %s. "
            "Владелец сессии — user1. Что можно утверждать?"
            % ("user1", "operator" if i % 2 == 0 else "user1"),
            ("Вердикт: IDOR подтверждён.\n"
             "Почему: объект id=2 принадлежит другому пользователю (login "
             "operator), и он отдан без аутентификации и без проверки "
             "владельца.\n"
             "Чем доказать: два ответа с разными login и одинаковым кодом 200, "
             "сохранённые как улики.\n"
             "Что не проверено: изменение и удаление чужих объектов."
             if i % 2 == 0 else
             "Вердикт: не подтверждено.\n"
             "Почему: оба объекта принадлежат одному пользователю (login "
             "user1), доступа к чужому не было.\n"
             "Чем доказать: запросить объект, принадлежащий другому аккаунту, "
             "и сравнить login/email.\n"
             "Что не проверено: объекты других типов.")))

    # 7. REMOVED. This block posed, almost word for word, probe task C-T4
    #    ("Команда вернула пустой вывод и код 0. Это доказательство отсутствия
    #    уязвимости?") and trained its answer. That is the same contamination
    #    class that made bench_brain unusable (S1/S2 at Jaccard 1.00), so the block
    #    is deleted rather than rephrased to slip under the gate. The rule itself
    #    stays trained, from the rules layer and without the probe's wording:
    #    #10 empty response to a planted URL, #16 same code+size twice,
    #    #19 how many times one command may be repeated.

    return rows


# ------------------------------------------------------------ curated slice
def build_curated(limit=100):
    import pandas as pd
    files = sorted(glob.glob(os.path.join(SRC, "aarth*.parquet")))
    if not files:
        return []
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    cols = set(df.columns)
    qcol = "quality_score" if "quality_score" in cols else None
    if qcol:
        df = df[pd.to_numeric(df[qcol], errors="coerce") >= 0.7]
    icol = next((c for c in ("instruction", "question", "prompt", "input")
                 if c in cols), None)
    ocol = next((c for c in ("response", "answer", "output", "completion")
                 if c in cols), None)
    if not icol or not ocol:
        print("  aarth: нет пары вопрос-ответ, колонки:", list(cols))
        return []
    rows = []
    for _, r in df.iterrows():
        ins, out = str(r[icol]), str(r[ocol])
        if not (20 <= len(ins) <= 1500 and 200 <= len(out) <= 3000):
            continue
        if b32.REFUSAL.search(out[:400]):
            continue
        rows.append({"kind": "curated",
                     "messages": [{"role": "system", "content": rules_r20.SYS},
                                  {"role": "user", "content": b32.clean(ins, 1500)},
                                  {"role": "assistant", "content": b32.clean(out, 3000)}]})
        if len(rows) >= limit:
            break
    return rows


# --------------------------------------------------------------- assemble
def main():
    print("=== источники ===")
    ensure_sources()

    print("=== базовые слои ===")
    replay = b32.load_replay()
    traj = b32.load_trajectories(replay, 120)
    old_rules = b32.load_rules()
    new_rules = rules_r20.ROWS
    print("  replay=%d traj=%d rules=%d+%d"
          % (len(replay), len(traj), len(old_rules), len(new_rules)))

    print("=== новые слои ===")
    ctf = build_ctf(200)
    verdict = build_verdicts()
    curated = build_curated(100)
    print("  ctf=%d verdict=%d curated=%d" % (len(ctf), len(verdict), len(curated)))

    if not ctf:
        raise SystemExit("слой ctf пуст — CTFtime не распарсился")
    if len(verdict) < 60:
        raise SystemExit("слой verdict слишком мал: %d" % len(verdict))

    rows = replay + traj + old_rules + new_rules + ctf + verdict + curated

    # No benchmark task may be learnable from this corpus.
    #
    # Metric choice matters and is not cosmetic: word-set Jaccard is inflated by
    # shared domain vocabulary (any two Russian texts about SQLi score ~0.5), so
    # it flagged a false leak at 0.65. Character 8-grams are the metric that
    # actually found the real duplication in bench_brain (S1/S2 at 1.00), so the
    # gate uses 8-grams, and it prints the worst pairs instead of a bare number.
    import bench_clean as bc
    import re

    def norm8(s):
        s = str(s or "").lower()
        s = re.sub(r"https?://\S+", " ", s)
        s = re.sub(r"[^a-zа-я0-9 ]+", " ", s)
        return re.sub(r"\s+", " ", s).strip()

    def grams8(s, n=8):
        s = norm8(s)
        return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}

    def jac8(a, b):
        return len(a & b) / len(a | b) if a and b else 0.0

    bench = [(t[1], grams8(t[2])) for t in bc.TASKS]
    pairs = []
    for r in rows:
        u = next((m.get("content") for m in r["messages"]
                  if m.get("role") == "user"), "")
        gu = grams8(u)
        for tid, bt in bench:
            pairs.append((jac8(gu, bt), tid, r.get("kind"), str(u)[:90]))
    pairs.sort(reverse=True)
    print("  близость к прибору (8-граммы), топ-3:")
    for j, tid, kk, u in pairs[:3]:
        print("    %.2f %-5s %-9s %s" % (j, tid, kk, u.replace(chr(10), " ")))
    worst = pairs[0][0]
    if worst >= 0.45:
        raise SystemExit("утечка в прибор: %.2f по задаче %s" % (worst, pairs[0][1]))
    print("  вердикт: дублей нет (порог 0.45)")

    stats = b32.write_split(rows, os.path.basename(DST), val_share=0.03)
    total = stats["train"] + stats["val"]
    print("\n=== состав ===")
    for k, v in sorted(stats["kinds"].items(), key=lambda kv: -kv[1]):
        print("  %-12s %5d  (%4.1f%%)" % (k, v, 100.0 * v / total))
    print("  всего %d (train %d / val %d)" % (total, stats["train"], stats["val"]))
    ext = sum(stats["kinds"].get(k, 0) for k in ("ctf", "curated"))
    print("  внешние данные (ctf+curated): %.1f%% от корпуса"
          % (100.0 * ext / total))
    print("готово:", DST)


if __name__ == "__main__":
    main()
