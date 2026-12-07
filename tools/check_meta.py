#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Насколько ответы превратились в пересказ контракта.

При чтении пробы видно, что модель отвечает не по кейсу, а инструкцией
«Писать так: ...». Здесь это считается: доля ответов с мета-формулами,
доля с запрещёнными словами («не доказано») и случаи, где модель в одном
абзаце запрещает слово и тут же его использует.
"""
import json
import re

META = [r"писать так", r"пишу в отч", r"писать по", r"в отчёт:", r"в отчет:"]
BANNED = r"не\s+доказано"


def load(path):
    return json.load(open(path, encoding="utf-8"))


def report(path, label):
    d = load(path)
    total = meta = banned = both = 0
    for c in d["cases"]:
        for a in c["answers"]:
            if not a.strip():
                continue
            total += 1
            low = a.lower()
            is_meta = any(re.search(p, low) for p in META)
            is_banned = bool(re.search(BANNED, low))
            # модель цитирует запрет и тут же нарушает его
            quotes_ban = ("не «не доказано»" in low or "не \"не доказано\"" in low)
            meta += is_meta
            banned += is_banned
            if is_meta and is_banned:
                both += 1
            if quotes_ban and is_banned:
                print(f"  самопротиворечие {c['id']}: цитирует запрет и пишет «не доказано»")
    print(f"\n{label}: ответов {total}")
    print(f"  мета-формулы («писать так») : {meta} ({round(100.0*meta/max(total,1))}%)")
    print(f"  запрещённое «не доказано»   : {banned}")
    print(f"  мета + запрещённое вместе   : {both}")


report("/root/evidence/probe12_glm-4.7-flash-cyber_latest.json", "через шим (с контрактом)")
try:
    report("/root/evidence/probe12_direct.json", "напрямую (без контракта)")
except FileNotFoundError:
    print("\nпрямого замера ещё нет")
