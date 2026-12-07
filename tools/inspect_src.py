#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inspect any candidate source before it is allowed into a corpus.

Supports parquet, jsonl, json and yaml. Prints shape, fields, length stats and
a few samples, plus how much of it is operational (contains a command or a
concrete technique) versus pure prose. This is the gate that redsec had to pass
before 6 000 of its rows were used; the same discipline applies to every new
source the operator names.

Usage: inspect_src.py <path> [--rows 3000] [--samples 3]
"""
import argparse
import json
import os
import re
import statistics
import sys

OP = re.compile(
    r"(?i)(\b(nmap|sqlmap|burp|msfconsole|metasploit|hydra|nikto|gobuster|ffuf|"
    r"dirsearch|nuclei|subfinder|amass|wpscan|john|hashcat|ncat|netcat|curl|wget|"
    r"python3?|bash|powershell|impacket|bloodhound|crackmapexec|mimikatz|rubeus|"
    r"certutil|reg\s+add|schtasks|wmic|systemctl)\b|--[a-z][a-z-]{2,}|"
    r"https?://|\bT\d{4}(\.\d{3})?\b|\bCVE-\d{4}-|\bCWE-\d+|\bSELECT\b|\bUNION\b)")


def load(path, limit):
    low = path.lower()
    if low.endswith(".parquet"):
        import pandas as pd
        df = pd.read_parquet(path)
        return df.head(limit).to_dict("records"), list(df.columns), len(df)
    if low.endswith((".jsonl", ".ndjson")):
        rows = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except Exception:
                    continue
                if len(rows) >= limit:
                    break
        return rows, (list(rows[0]) if rows else []), len(rows)
    if low.endswith(".json"):
        d = json.load(open(path, encoding="utf-8"))
        rows = d if isinstance(d, list) else [d]
        return rows[:limit], (list(rows[0]) if rows else []), len(rows)
    if low.endswith((".yaml", ".yml")):
        import yaml
        d = yaml.safe_load(open(path, encoding="utf-8"))
        rows = d if isinstance(d, list) else [d]
        return rows[:limit], (list(rows[0]) if isinstance(rows[0], dict) else []), len(rows)
    return [], [], 0


def as_text(v, depth=0):
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float, bool)) or v is None:
        return str(v)
    if depth > 2:
        return str(v)[:200]
    if isinstance(v, dict):
        return " ".join(as_text(x, depth + 1) for x in v.values())
    if isinstance(v, list):
        return " ".join(as_text(x, depth + 1) for x in v)
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--rows", type=int, default=3000)
    ap.add_argument("--samples", type=int, default=3)
    a = ap.parse_args()

    rows, cols, total = load(a.path, a.rows)
    print("файл:", a.path, "| записей:", total, "| прочитано:", len(rows))
    print("поля:", cols)
    if not rows:
        print("пусто")
        return 1

    lengths, ops = [], 0
    for r in rows:
        t = as_text(r)
        lengths.append(len(t))
        if OP.search(t):
            ops += 1
    print("длина текста: медиана %d, p90 %d, max %d"
          % (statistics.median(lengths), sorted(lengths)[int(len(lengths) * .9)], max(lengths)))
    print("операционных записей (команда/техника/URL/CVE): %d из %d (%.0f%%)"
          % (ops, len(rows), 100.0 * ops / len(rows)))

    for i, r in enumerate(rows[:a.samples], 1):
        print("\n--- образец %d ---" % i)
        if isinstance(r, dict):
            for kk, vv in list(r.items())[:6]:
                s = as_text(vv).replace("\n", " ")
                print("  %-18s %s" % (kk[:18], s[:320]))
        else:
            print(" ", as_text(r)[:400])
    return 0


if __name__ == "__main__":
    sys.exit(main())
