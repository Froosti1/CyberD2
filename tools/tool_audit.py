#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Аудит инструментов: заявленный allowlist vs реестр панели vs факты исполнения.

Три независимых источника:
  1) SHIM_TOOL_ALLOW из /etc/llm-shim-ollama.env — что модель видит;
  2) база панели: part с type=tool — сколько вызовов, сколько завершились
     успешно, сколько с ошибкой (эмпирика «работает»);
  3) бинарники на PATH и скрипты в /root — чем инструменты опираются.

Итог — таблица: инструмент | в allowlist | вызывался | ok | err | вердикт.
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys

ENV = "/etc/llm-shim-ollama.env"
DB = "/root/.local/share/cyberstrike/cyberstrike.db"

BINARIES = ["nmap", "nuclei", "ffuf", "katana", "httpx", "subfinder", "sqlmap",
            "whatweb", "nikto", "gobuster", "dirsearch", "wafw00f", "arjun",
            "curl", "jq", "dig", "openssl", "ncat", "hydra", "smbclient",
            "enum4linux", "trufflehog", "jwt_tool", "gospider", "naabu"]

SCRIPTS = ["http_diff.py", "browser_proof.py", "evid.sh", "evidence_ingest.py",
           "evidence_ids.py", "evid_single.py", "site_prescan.py",
           "payload_lab.py", "cf-fetch", "browser_diff_check.sh"]


def allowlist():
    src = open(ENV, encoding="utf-8").read()
    m = re.search(r'SHIM_TOOL_ALLOW=["\']?([^"\'\n]*)', src)
    return [x.strip() for x in m.group(1).split(",") if x.strip()] if m else []


def db_stats():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = con.execute(
        "select json_extract(data,'$.tool') as tool,"
        "       json_extract(data,'$.state.status') as st,"
        "       count(*) from part"
        " where json_extract(data,'$.type')='tool'"
        " group by tool, st").fetchall()
    stats = {}
    for tool, st, n in rows:
        if not tool:
            continue
        d = stats.setdefault(tool, {"ok": 0, "err": 0, "other": 0, "n": 0})
        d["n"] += n
        if (st or "").lower() in ("completed", "ok", "success"):
            d["ok"] += n
        elif (st or "").lower() in ("error", "failed"):
            d["err"] += n
        else:
            d["other"] += n
    # когда инструмент вызывался последний раз
    last = {}
    for tool, ts in con.execute(
            "select json_extract(data,'$.tool'), max(time_created) from part"
            " where json_extract(data,'$.type')='tool' group by 1"):
        if tool:
            last[tool] = ts
    return stats, last


def bin_version(b):
    path = shutil.which(b)
    if not path:
        return None, None
    try:
        out = subprocess.run([b, "--version"], capture_output=True, text=True,
                             timeout=15).stdout.splitlines()
        ver = out[0][:60] if out else ""
    except Exception:
        ver = ""
    return path, ver


def main():
    names = allowlist()
    stats, last = db_stats()

    print("=== 1. ALLOWLIST (%d) ===" % len(names))
    for i, n in enumerate(names, 1):
        s = stats.get(n, {})
        n_ok = s.get("ok", 0)
        n_err = s.get("err", 0)
        if s.get("n"):
            verdict = "OK" if n_ok and not n_err else ("OK*" if n_ok else "ERR")
        else:
            verdict = "не вызывался"
        print("%2d %-22s вызовов=%-4s ok=%-4s err=%-3s %s"
              % (i, n, s.get("n", 0), n_ok, n_err, verdict))

    extra = [t for t in stats if t not in names]
    print("\nвне allowlist, но вызывались: %s" % (", ".join(sorted(extra)) or "—"))

    print("\n=== 2. БИНАРНИКИ ===")
    miss = []
    for b in BINARIES:
        p, v = bin_version(b)
        if p:
            print("  %-12s OK   %s" % (b, v or "(нет вывода версии)"))
        else:
            miss.append(b)
            print("  %-12s MISSING" % b)
    print("нет: %s" % (", ".join(miss) or "—"))

    print("\n=== 3. СКРИПТЫ /root ===")
    for s in SCRIPTS:
        p = "/root/" + s
        if os.path.exists(p):
            st = os.stat(p)
            print("  %-24s OK  %6d Б  exec=%s" % (s, st.st_size, bool(st.st_mode & 0o111)))
        else:
            print("  %-24s MISSING" % s)

    return 0


if __name__ == "__main__":
    sys.exit(main())
