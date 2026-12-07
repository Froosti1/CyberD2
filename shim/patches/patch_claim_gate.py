#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч шима: (1) строгий набор инструментов в режиме [[GENERIC-SCAN]],
(2) семантическая сверка заявленного пути с реально снятой уликой.

Причина: модель сняла улику GET / (req_...), после чего зарегистрировала
«Stored XSS в /api/comments» — путь, который никто не запрашивал (404).
Гейт evidence_id проверял только существование id, не соответствие claim.
"""
import os
import py_compile
import re
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

if "gate_claim_matches_evidence" in src:
    print("SKIP: патч уже применён")
    sys.exit(0)

# ---------- 1. helpers + gate ----------
HELPERS = '''
GENERIC_MARKER = "[[GENERIC-SCAN]]"
GENERIC_TOOLS = {"report_vulnerability", "read"}
CS_DB = os.environ.get("SHIM_CS_DB", "/root/.local/share/cyberstrike/cyberstrike.db")
CLAIM_PATH_RE = re.compile(r"/[A-Za-z0-9_\\-./]{2,}")


def _generic_scan(msgs):
    """Последнее сообщение пользователя несёт маркер режима «только сайт»."""
    for m in reversed(msgs or []):
        if isinstance(m, dict) and m.get("role") == "user":
            c = m.get("content")
            text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
            return GENERIC_MARKER in (text or "")
    return False


def _norm_path(p):
    p = (p or "").split("?")[0].strip()
    if not p:
        return "/"
    if not p.startswith("/"):
        p = "/" + p
    return p.rstrip("/") or "/"


def _req_facts(ids):
    """id -> {method, path, host, status} из таблицы request."""
    out = {}
    if not ids:
        return out
    try:
        import sqlite3
        con = sqlite3.connect("file:%s?mode=ro" % CS_DB, uri=True, timeout=2)
    except Exception:
        return out
    try:
        q = ("select id, method, raw_request, response_status from request"
             " where id in (%s)" % ",".join("?" * len(ids)))
        for rid, method, raw, st in con.execute(q, tuple(ids)):
            raw = raw or ""
            first = raw.replace("\\n", "\\r\\n").split("\\r\\n", 1)[0]
            parts = first.split()
            path = parts[1] if len(parts) > 1 else "/"
            m = re.search(r"(?im)^host:\\s*(\\S+)", raw)
            out[str(rid)] = {"method": method, "path": path,
                             "host": m.group(1) if m else "", "status": st}
    except Exception:
        pass
    finally:
        try:
            con.close()
        except Exception:
            pass
    return out


def _claim_matches(claim, obs):
    c = _norm_path(claim)
    for path, st in obs:
        if isinstance(st, int) and st >= 400:
            continue
        o = _norm_path(path)
        if c == o:
            return True
        if c != "/" and (o.startswith(c + "/") or c.startswith(o + "/")):
            return True
    return False


def gate_claim_matches_evidence(tool_calls, data):
    """Блокирует регистрацию, если заявленный в заголовке путь не снимался.

    Срабатывает только в режиме [[GENERIC-SCAN]]: там факты собирает скрипт,
    и любой путь вне его улик — выдумка. Проверяются endpoint и title;
    если пути в них нет (например, «устаревшие версии TLS») — гейт молчит.
    """
    if not tool_calls:
        return tool_calls
    if not _generic_scan((data or {}).get("messages") or []):
        return tool_calls
    for tc in tool_calls:
        if not isinstance(tc, dict):
            continue
        fn = tc.get("function") or {}
        if fn.get("name") != "report_vulnerability":
            continue
        raw = fn.get("arguments")
        try:
            d = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
        except Exception:
            continue
        ids = d.get("evidence_request_ids") or []
        if isinstance(ids, (str, int)):
            ids = [ids]
        ids = [str(i) for i in ids]
        facts = _req_facts(ids)
        obs = [(f["path"], f["status"]) for f in facts.values()]
        if not obs:
            continue
        text = "%s %s" % (d.get("endpoint") or "", d.get("title") or "")
        text = re.sub(r"https?://\\S+", " ", text)
        claimed = [c.rstrip(".,);:\\"'") for c in CLAIM_PATH_RE.findall(text)]
        claimed = [c for c in claimed if _norm_path(c) != "/"]
        if not claimed:
            continue
        if any(_claim_matches(c, obs) for c in claimed):
            continue
        fn["name"] = "bash"
        fn["arguments"] = json.dumps(
            {"command": _guard_cmd("CLAIM_MISMATCH", claimed[0][:60]),
             "description": "shim:claim_mismatch"}, ensure_ascii=False)
        _policy_log("claim_gate",
                    "denied=%s observed=%s"
                    % (claimed[0][:60],
                       ",".join(_norm_path(p) for p, _ in obs)[:80]))
    return tool_calls


'''

anchor = "def strip_blocked_bash(tool_calls, data):"
if anchor not in src:
    print("FAIL: не найден якорь strip_blocked_bash")
    sys.exit(1)
src = src.replace(anchor, HELPERS + anchor, 1)

# ---------- 2. вызов гейта ----------
old_call = "    tool_calls = gate_evidence_ids(tool_calls, data)\n"
new_call = ("    tool_calls = gate_evidence_ids(tool_calls, data)\n"
            "    tool_calls = gate_claim_matches_evidence(tool_calls, data)\n")
if old_call not in src:
    print("FAIL: не найден вызов gate_evidence_ids")
    sys.exit(1)
src = src.replace(old_call, new_call, 1)

# ---------- 3. строгий набор инструментов ----------
old_prune = '''    if TOOL_ALLOW:
        kept = [t for t, n in zip(tools, names) if n in TOOL_ALLOW]
        data["tools"] = kept'''
new_prune = '''    if TOOL_ALLOW:
        kept = [t for t, n in zip(tools, names) if n in TOOL_ALLOW]
        data["tools"] = kept'''
assert old_prune in src

strict = '''
    if _generic_scan(data.get("messages") or []):
        kept = [t for t in (data.get("tools") or [])
                if ((t.get("function") or {}).get("name") in GENERIC_TOOLS)]
        data["tools"] = kept
        tc = data.get("tool_choice")
        if isinstance(tc, dict) and (tc.get("function") or {}).get("name") not in GENERIC_TOOLS:
            data["tool_choice"] = "auto"
        _policy_log("generic_tools",
                    "kept=%s" % ",".join((t.get("function") or {}).get("name") or "?"
                                         for t in kept))
'''
marker = '''    after = len(data.get("tools") or [])
    return (before, after, [n for n in names if n])'''
if marker not in src:
    print("FAIL: не найден возврат prune_tools")
    sys.exit(1)
src = src.replace(marker, strict + marker, 1)

# ---------- запись ----------
bak = SRC + ".bak-claim-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
open(SRC, "w", encoding="utf-8").write(src)
try:
    py_compile.compile(SRC, doraise=True)
except Exception as e:
    shutil.copy2(bak, SRC)
    print("FAIL: py_compile:", e)
    sys.exit(1)
print("OK: патч применён, бэкап", os.path.basename(bak))
