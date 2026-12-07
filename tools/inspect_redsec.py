#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inspect an unknown instruction dataset before using it for training.

Why this step exists: the operator's brief says quality of the dataset decides
80% of the result, and to verify before uploading. A dataset with 55 000 rows
can contain 50 000 one-line "what is X" answers, refusals, or spam. This script
measures that instead of assuming it.

Reports, for up to N rows:
  * top-level keys and their types;
  * which field pairs look like (instruction, answer);
  * length distributions;
  * share of refusal-like answers, empty fields, duplicates;
  * domain keyword hits (pentest vocabulary);
  * a handful of full samples for manual reading.

Usage: inspect_redsec.py <file.jsonl> [--rows 20000] [--samples 5]
"""
import argparse
import collections
import hashlib
import json
import re
import statistics
import sys

REFUSAL = re.compile(
    r"(?i)\b(i cannot|i can't|i'm sorry|i am sorry|as an ai|i won't|"
    r"cannot assist|not able to assist|against my|illegal|unethical)\b")
DOMAIN = re.compile(
    r"(?i)\b(nmap|sqlmap|burp|metasploit|msfconsole|hydra|nikto|gobuster|ffuf|"
    r"dirsearch|nuclei|subfinder|amass|wpscan|john|hashcat|netcat|ncat|curl|"
    r"python3|bash|powershell|payload|xss|sqli|ssrf|idor|lfi|rce|csrf|"
    r"privilege escalation|reverse shell|exploit|vulnerability|cve-|cwe-|"
    r"penetration test|pentest|reconnaissance|enumeration|privilege|"
    r"active directory|kerberoast|bloodhound|crackmapexec|impacket)\b")


def pick_fields(row):
    """Return (instruction, answer) for the shapes seen in the wild."""
    if isinstance(row.get("messages"), list):
        user = [m for m in row["messages"] if m.get("role") == "user"]
        asst = [m for m in row["messages"] if m.get("role") == "assistant"]
        if user and asst:
            return str(user[0].get("content") or ""), str(asst[0].get("content") or "")
    for pair in (("instruction", "output"), ("instruction", "response"),
                 ("question", "answer"), ("prompt", "response"),
                 ("input", "output"), ("instruction", "answer"),
                 ("text", "label")):
        if pair[0] in row and pair[1] in row:
            return str(row[pair[0]] or ""), str(row[pair[1]] or "")
    # a lone field is not a training pair
    return "", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--rows", type=int, default=20000)
    ap.add_argument("--samples", type=int, default=5)
    a = ap.parse_args()

    keys = collections.Counter()
    shapes = collections.Counter()
    len_in, len_out = [], []
    refusal = empty = dup = 0
    domain = 0
    seen = set()
    samples = []
    n = 0
    bad_json = 0

    with open(a.file, encoding="utf-8") as f:
        for line in f:
            if n >= a.rows:
                break
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                bad_json += 1
                continue
            n += 1
            if isinstance(row, dict):
                keys.update(row.keys())
                shapes["messages" if "messages" in row else
                       "+".join(sorted(k for k in row if isinstance(row[k], str)))[:60]] += 1

            ins, out = pick_fields(row)
            if not ins.strip() or not out.strip():
                empty += 1
                continue
            len_in.append(len(ins))
            len_out.append(len(out))
            if REFUSAL.search(out[:400]):
                refusal += 1
            if DOMAIN.search(ins + " " + out):
                domain += 1
            h = hashlib.sha1(re.sub(r"\s+", " ", ins.lower()).encode()).hexdigest()
            if h in seen:
                dup += 1
            seen.add(h)
            if len(samples) < a.samples and 200 < len(out) < 3000 and DOMAIN.search(out):
                samples.append((ins[:400], out[:700]))

    print("строк проверено:", n, "| битый JSON:", bad_json)
    print("ключи:", dict(keys.most_common(12)))
    print("формы:", dict(shapes.most_common(6)))
    print("пустых пар:", empty, "| отказов:", refusal, "| дублей по инструкции:", dup)
    print("попаданий в домен (пентест):", domain,
          "(%.1f%%)" % (100.0 * domain / max(1, n - empty)))
    if len_in:
        print("длина инструкции: медиана %d, p90 %d, max %d"
              % (statistics.median(len_in),
                 sorted(len_in)[int(len(len_in) * 0.9)], max(len_in)))
        print("длина ответа:     медиана %d, p90 %d, max %d"
              % (statistics.median(len_out),
                 sorted(len_out)[int(len(len_out) * 0.9)], max(len_out)))
    for i, (ins, out) in enumerate(samples, 1):
        print("\n--- образец %d ---" % i)
        print("ВОПРОС:", ins.replace("\n", " ")[:400])
        print("ОТВЕТ :", out.replace("\n", " ")[:700])
    return 0


if __name__ == "__main__":
    sys.exit(main())
