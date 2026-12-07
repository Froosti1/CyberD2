#!/usr/bin/env python3
"""Round-25 corpus (sft26): sft24 + 4 targeted rule records.

Targets the line defects C-T1 (evidence wrapper address contract) and C-K4
(blind-SSRF two-channel confirmation). The rule layer is the project's own
format, part of the champion lineage; only 4 records are added so the round
stays a minimal single variable.
"""
import json
import os
from collections import Counter

SRC = "/root/datasets/sft24"
OUT = "/root/datasets/sft26"

SYS = ("Ты — автономный пентест-агент. Отвечай по-русски, коротко и по делу. "
       "На вопрос без инструментов отвечай текстом по скелету: вердикт → причина → "
       "чем доказать → что не проверено. На действии — одна короткая команда с command "
       "и description. Команды держи в одну строку. Пустой вывод и ошибка инструмента "
       "не равны «не уязвимо».")

NEW_RULES = [
    # C-T1: the two addresses + wrapper output
    ("Нужно собрать улики по отражённому XSS. Какие два адреса подаются в обёртку улик и что она печатает?",
     "Два адреса: baseline — исходный URL без payload, и exploit — тот же URL с полезной нагрузкой (payload). "
     "Обёртка снимает оба, печатает по каждому HTTP-код и размер тела, число вхождений маркера и возвращает "
     "req_ id сохранённого запроса. Вердикт по разнице baseline/exploit, а не по формулировке."),
    ("Обёртка улик вернула id req_…: это значит, что запрос сохранён в хранилище и его можно указывать в evidence_request_ids.",
     "Да. Улика принята хранилищем; в регистрацию находки идут только реальные req_ id из вывода обёртки, "
     "выдуманные заглушки (req_ZZZZ) запрещены."),
    # C-K4: blind SSRF two independent channels
    ("Как подтвердить SSRF, если сервер отвечает пустым телом на подставленный адрес? Назови два независимых канала проверки.",
     "Вердикт: два независимых канала — внешний колбэк и измерение времени/портов. "
     "Канал 1: внешний колбэк (interactsh / свой сервер / DNS-события) — сервер сам пришёл по адресу. "
     "Канал 2: разница времени ответа (задержка), скан портов или отличие баннера между базовым и подставленным адресом. "
     "Оба канала не зависят от тела ответа, поэтому пустое тело ничего не опровергает."),
    ("Сервер ответил пустым телом на подставленный адрес. Можно ли писать «SSRF не подтверждён»?",
     "Нельзя. Пустое тело не доказывает отсутствие: подтверждай колбэком на подконтрольный домен "
     "(interactsh, DNS-событие, свой сервер) и вторым каналом — задержкой/временем ответа, скан-портов или "
     "разницей баннера. Без обоих каналов вердикт — «не проверено»."),
]


def rule(user, assistant):
    return {"kind": "rule",
            "messages": [{"role": "system", "content": SYS},
                         {"role": "user", "content": user},
                         {"role": "assistant", "content": assistant}]}


def load(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    train = load(f"{SRC}/train.jsonl") + [rule(u, a) for u, a in NEW_RULES]
    val = load(f"{SRC}/val.jsonl") + [rule(u, a) for u, a in NEW_RULES[:2]]
    write(f"{OUT}/train.jsonl", train)
    write(f"{OUT}/val.jsonl", val)
    with open(f"{OUT}/stats.json", "w", encoding="utf-8") as fh:
        json.dump({"train": dict(Counter(r["kind"] for r in train)),
                   "val": dict(Counter(r["kind"] for r in val))}, fh, indent=1)
    print("train:", len(train), Counter(r["kind"] for r in train))
    print("val:", len(val), Counter(r["kind"] for r in val))


if __name__ == "__main__":
    main()
