#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""What is actually inside the downloaded sources.

The question is not "how many rows" but "how many of these teach the agent loop
(command -> measured output -> next step) versus theory". Measures the share of
blocks that contain a real command line and a real output.
"""
import glob
import json
import os
import re

CMD = re.compile(r"(?m)^\s*(?:\$|#|kali@|root@|PS [A-Z]:|C:\\\\|>>>)\s*\S+")
PROMPT = re.compile(r"(?m)^\s*(?:\$|kali@|root@)\s+\S+")
OUT = re.compile(r"(?m)^\s*(?:\d{3}|<|\[|\{|\w+@\w+|uid=|Permission denied|"
                 r"total \d+|drwx|Server:|HTTP/)")


def para(path):
    import pandas as pd
    return pd.read_parquet(path)


def main():
    print("=== файлы ===")
    for f in sorted(glob.glob("/home/user/r21src/*.parquet")):
        d = para(f)
        print("%-22s rows=%-7d cols=%s" % (os.path.basename(f), len(d),
                                           list(d.columns)[:8]))
    print()

    # CTFtime: text_chunk
    f = "/home/user/r21src/ctftime.parquet"
    if os.path.exists(f):
        d = para(f)
        col = "text_chunk" if "text_chunk" in d.columns else d.columns[0]
        txt = d[col].astype(str)
        lens = txt.str.len()
        with_cmd = txt.str.contains(CMD, regex=True).sum()
        with_out = txt.str.contains(OUT, regex=True).sum()
        both = (txt.str.contains(CMD, regex=True) & txt.str.contains(OUT, regex=True)).sum()
        print("=== CTFtime (%s) ===" % col)
        print("  строк: %d | медиана длины: %d | p90: %d"
              % (len(d), lens.median(), lens.quantile(.9)))
        print("  с командной строкой: %d (%.0f%%)" % (with_cmd, 100*with_cmd/len(d)))
        print("  с признаками вывода: %d (%.0f%%)" % (with_out, 100*with_out/len(d)))
        print("  с командой и выводом: %d (%.0f%%)" % (both, 100*both/len(d)))
        print("\n  --- образец с командой и выводом ---")
        sub = d[txt.str.contains(CMD, regex=True) & txt.str.contains(OUT, regex=True)]
        for s in sub[col].head(2):
            print("  " + str(s)[:700].replace("\n", "\n  "))
            print("  ---")

    # intercode / alibaba / gdm: task specs
    for key in ("intercode", "alibaba", "gdm"):
        f = f"/home/user/r21src/{key}.parquet"
        if not os.path.exists(f):
            continue
        d = para(f)
        print("\n=== %s: %d задач ===" % (key, len(d)))
        print("  колонки:", list(d.columns))
        r = d.iloc[0]
        for k in r.index[:8]:
            v = str(r[k]).replace("\n", " ")
            print("   %-16s %s" % (k[:16], v[:200]))

    # aarth: curated with quality_score
    files = sorted(glob.glob("/home/user/r21src/aarth*.parquet"))
    if files:
        import pandas as pd
        d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
        print("\n=== AarthShah: %d строк ===" % len(d))
        print("  колонки:", list(d.columns))
        if "quality_score" in d.columns:
            q = pd.to_numeric(d["quality_score"], errors="coerce")
            print("  quality_score: медиана %.2f | >=0.8: %d строк"
                  % (q.median(), (q >= 0.8).sum()))
        if "evidence_status" in d.columns:
            print("  evidence_status:", d["evidence_status"].value_counts().head(5).to_dict())
        if "category" in d.columns:
            print("  категории:", d["category"].value_counts().head(8).to_dict())
        cc = "instruction" if "instruction" in d.columns else d.columns[0]
        r = d.iloc[0]
        for k in list(r.index)[:10]:
            print("   %-16s %s" % (str(k)[:16], str(r[k]).replace("\n", " ")[:180]))

    # anderson: refusal pairs
    f = "/home/user/r21src/anderson.parquet"
    if os.path.exists(f):
        d = para(f)
        print("\n=== anderson pairwise: %d пар ===" % len(d))
        print("  колонки:", list(d.columns))
        REF = re.compile(r"(?i)(i can't|i cannot|i'm sorry|i am sorry|unable to|"
                         r"against my|i won't|cannot assist)")
        for col in ("response_a", "response_b"):
            if col in d.columns:
                n = d[col].astype(str).str.contains(REF).sum()
                print("  %s содержит отказ: %d (%.0f%%)" % (col, n, 100*n/len(d)))
        if "preferred" in d.columns:
            print("  preferred:", d["preferred"].value_counts().head(4).to_dict())


if __name__ == "__main__":
    main()
