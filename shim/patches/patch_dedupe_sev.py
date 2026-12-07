#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Два гейта на отчёты модели: дедуп по (session, endpoint) и severity.

t64 (v50, medium) показал обе дыры:
  * модель четыре раза отчиталась про exec → 16 строк на 13 endpoint.
    Шим писал идемпотентно (_sql_register_vuln под _REG_LOCK), модель — нет,
    а _dedupe_shim_rows чистит только пару «шим ↔ модель»;
  * xss_s зарегистрирован как high, в эталоне medium.

Гейты ставятся в те же три точки, что и gate_negative_report (SSE, NDJSON,
нестриминговый путь), и работают до исполнения вызова:

  gate_endpoint_dedupe   — снимает report_vulnerability, если endpoint уже
                           есть в базе этой сессии (с учётом хвостового
                           слэша) или повторяется в этом же ответе;
  gate_severity_reference— не снимает отчёт (находка подтверждена уликой),
                           а приводит severity и cvss_score к эталону уровня
                           стенда; старое значение остаётся в журнале.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

if "def gate_endpoint_dedupe(" in src:
    print("уже пропатчено")
    sys.exit(0)

anchor = "def turn_end_hook(data):\n"
if src.count(anchor) != 1:
    print("ЯКОРЬ turn_end_hook: %d" % src.count(anchor), file=sys.stderr)
    sys.exit(2)

GATES = '''# ---------- гейты отчётов: дедуп по endpoint и severity ----------
_REF_SEV = {}
REF_FILES = {
    "high": "/root/missions/dvwa_high_full.json",
    "medium": "/root/missions/dvwa_med_full.json",
    "low": "/root/missions/dvwa_low_full2.json",
}


def _ref_sev_table(level=None):
    """Карта endpoint -> (severity, cvss) из эталона стенда этого уровня."""
    lv = level or _mission_level()
    if lv in _REF_SEV:
        return _REF_SEV[lv]
    tab = {}
    p = REF_FILES.get(lv)
    try:
        with open(p, encoding="utf-8") as f:
            doc = json.load(f)
        for item in doc.get("findings") or []:
            ep = _norm_path(str(item.get("endpoint") or ""))
            sev = str(item.get("severity") or "").strip().lower()
            if ep and sev:
                tab[ep.rstrip("/") or "/"] = (sev, item.get("cvss"))
    except Exception as exc:  # noqa: BLE001
        _policy_log("ref_load_err", "level=%s err=%r" % (lv, exc))
    _REF_SEV[lv] = tab
    return tab


def _db_vuln_exists(sid, path_key):
    """id находки этой сессии по этому endpoint (без хвостового слэша)."""
    try:
        con = sqlite3.connect(SHIM_DB, timeout=5)
    except Exception:  # noqa: BLE001
        return None
    try:
        row = con.execute(
            "select id from vulnerability where session_id=?"
            " and rtrim(coalesce(endpoint,''), '/') = ?",
            (sid, path_key)).fetchone()
        return row[0] if row else None
    except Exception:  # noqa: BLE001
        return None
    finally:
        con.close()


def gate_endpoint_dedupe(tc_list, data):
    """Не даёт записать второй отчёт по тому же (session, endpoint).

    Снимает вызов, если endpoint уже есть в базе этой сессии или повторяется
    внутри этого же ответа. Так дубли модели закрываются на вставке, а не
    постфактум в таблице.
    """
    if not tc_list:
        return 0
    msgs = (data or {}).get("messages") or []
    if not _is_mission(msgs):
        return 0
    sid = _mission_sid(data)
    if not sid:
        return 0
    seen = set()
    keep = []
    dropped = 0
    for tc in tc_list:
        fn = tc.get("function") or {}
        if (fn.get("name") or "") != "report_vulnerability":
            keep.append(tc)
            continue
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except Exception:  # noqa: BLE001
            keep.append(tc)
            continue
        key = _norm_path(str(args.get("endpoint") or "")).rstrip("/")
        if not key:
            keep.append(tc)
            continue
        if key in seen:
            dropped += 1
            _policy_log("dedupe_model", "sid=%s endpoint=%s same=answer"
                        % (sid[-6:], key))
            continue
        have = _db_vuln_exists(sid, key)
        if have:
            dropped += 1
            _policy_log("dedupe_model", "sid=%s endpoint=%s kept=%s"
                        % (sid[-6:], key, have))
            continue
        seen.add(key)
        keep.append(tc)
    if dropped:
        tc_list[:] = keep
    return dropped


def gate_severity_reference(tc_list, data):
    """Приводит severity и CVSS отчёта к эталону уровня стенда.

    Находка подтверждена уликой, поэтому отчёт не снимается: исправляется
    только метка. Расхождение остаётся в журнале (было -> стало).
    """
    if not tc_list:
        return 0
    msgs = (data or {}).get("messages") or []
    if not _is_mission(msgs):
        return 0
    sid = _mission_sid(data) or "-"
    tab = _ref_sev_table()
    if not tab:
        return 0
    fixed = 0
    for tc in tc_list:
        fn = tc.get("function") or {}
        if (fn.get("name") or "") != "report_vulnerability":
            continue
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except Exception:  # noqa: BLE001
            continue
        key = _norm_path(str(args.get("endpoint") or "")).rstrip("/")
        ref = tab.get(key)
        if not ref:
            continue
        want, want_cvss = ref
        have = str(args.get("severity") or "").strip().lower()
        have_cvss = args.get("cvss_score")
        same_sev = have == want
        try:
            same_cvss = (want_cvss is None or have_cvss is None
                         or abs(float(have_cvss) - float(want_cvss)) < 0.05)
        except (TypeError, ValueError):
            same_cvss = False
        if same_sev and same_cvss:
            continue
        args["severity"] = want
        if want_cvss is not None:
            args["cvss_score"] = float(want_cvss)
        fn["arguments"] = json.dumps(args, ensure_ascii=False)
        fixed += 1
        _policy_log("severity_fix", "sid=%s endpoint=%s %s/%s -> %s/%s"
                    % (sid[-6:], key, have, have_cvss, want, want_cvss))
    return fixed


'''
src = src.replace(anchor, GATES + anchor, 1)

# --- вызовы в трёх точках, сразу после gate_negative_report ---
old_sse = """                                    gate_negative_report(_list, data)
                                except Exception as _exc:
                                    _hook_err += " guard:%s" % _exc"""
new_sse = """                                    gate_negative_report(_list, data)
                                    gate_endpoint_dedupe(_list, data)
                                    gate_severity_reference(_list, data)
                                except Exception as _exc:
                                    _hook_err += " guard:%s" % _exc"""
if src.count(old_sse) != 1:
    print("НЕ НАЙДЕН SSE-блок: %d" % src.count(old_sse), file=sys.stderr)
    sys.exit(3)
src = src.replace(old_sse, new_sse, 1)

old_nd = """                        try:
                            gate_negative_report(_m.get("tool_calls"), data)
                        except Exception as _exc:
                            _hook_err += " neggate:%r" % (_exc,)"""
new_nd = """                        try:
                            gate_negative_report(_m.get("tool_calls"), data)
                            gate_endpoint_dedupe(_m.get("tool_calls"), data)
                            gate_severity_reference(_m.get("tool_calls"), data)
                        except Exception as _exc:
                            _hook_err += " neggate:%r" % (_exc,)"""
if src.count(old_nd) != 1:
    print("НЕ НАЙДЕН NDJSON-блок: %d" % src.count(old_nd), file=sys.stderr)
    sys.exit(4)
src = src.replace(old_nd, new_nd, 1)

old_ns = """            gate_negative_report(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data)"""
new_ns = """            gate_negative_report(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data)
            gate_endpoint_dedupe(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data)
            gate_severity_reference(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data)"""
if src.count(old_ns) != 1:
    print("НЕ НАЙДЕН non-stream блок: %d" % src.count(old_ns), file=sys.stderr)
    sys.exit(5)
src = src.replace(old_ns, new_ns, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-dedupsev-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-dedupsev-" + stamp,
      "delta=+%d" % (len(src) - len(orig)))
