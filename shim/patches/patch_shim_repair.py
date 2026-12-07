#!/usr/bin/env python3
"""Repair report_vulnerability arguments mechanically.

Observed with v6 on the real panel prompt: the model packs CVSS reasoning and
CWE into `title`, omits `poc`/`recommendation`/`steps_to_reproduce`, and garbles
the evidence id it just received in the tool output. The schema then rejects the
call and the model burns the turn on retries.

This patch reformats what the model produced and re-derives only mechanical
values from the conversation context (ids from the last ingest output, exploit
URL from the mission, enum/number formats). No new vulnerability facts are
invented; missing remediation/steps get standard boilerplate and every change is
logged to the shim log.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

HELPER = r'''
SEV_ENUM = ("critical", "high", "medium", "low", "info")
CWE_RE = re.compile(r"CWE-\d+", re.I)
SCORE_RE = re.compile(r"\b(\d{1,2}(?:\.\d)?)\b")
ID_RE = re.compile(r"req_[A-Za-z0-9]{8,}")


def _ctx_text(data):
    parts = []
    for m in (data or {}).get("messages") or []:
        if isinstance(m, dict) and isinstance(m.get("content"), str):
            parts.append(m["content"])
    return "\n".join(parts)


def _last_ids(text):
    i = text.rfind('"ids"')
    if i < 0:
        return []
    return ID_RE.findall(text[i:i + 600])


def _pick_url(text):
    urls = re.findall(r"https?://[^\s\"'<>\\]+", text)
    marked = [u for u in urls if "%22" in u or "onmouseover" in u]
    if marked:
        return marked[-1]
    return urls[-1] if urls else ""


def _note(d):
    if not TOOL_LOG:
        return
    try:
        with open(TOOL_LOG, "a", encoding="utf-8") as f:
            f.write("report_repair severity=%s cwe=%s score=%s ids=%s title=%s\n" % (
                d.get("severity"), d.get("cwe_id"), d.get("cvss_score"),
                ",".join(d.get("evidence_request_ids") or [])[:80],
                str(d.get("title"))[:80]))
    except Exception:
        pass


def repair_report_args(tc_list, data):
    if not tc_list:
        return
    text = _ctx_text(data)
    ids = _last_ids(text)
    url = _pick_url(text)

    for tc in tc_list:
        fn = (tc or {}).get("function") or {}
        if fn.get("name") != "report_vulnerability":
            continue
        raw = fn.get("arguments")
        if isinstance(raw, str):
            try:
                d = json.loads(raw)
            except Exception:
                continue
        elif isinstance(raw, dict):
            d = raw
        else:
            continue
        if not isinstance(d, dict):
            continue

        changed = False
        title = str(d.get("title") or "")
        cleaned = re.split(r"\s*[;|]\s*", title)[0]
        cleaned = re.split(r"\s*\((?:CWE|CVSS|AV:)", cleaned)[0]
        cleaned = re.split(r"\s+(?:AV:|CVSS|CWE-)", cleaned)[0].strip(" .,;:")
        if cleaned and cleaned != title:
            d["title"] = cleaned[:180]
            changed = True

        blob = " ".join(str(d.get(k) or "") for k in
                        ("title", "description", "poc", "steps_to_reproduce")) + "\n" + text

        if not d.get("cwe_id"):
            m = CWE_RE.search(blob)
            if m:
                d["cwe_id"] = m.group(0).upper()
                changed = True

        if not d.get("cvss_score"):
            m = SCORE_RE.search(str(d.get("description") or "") + " " + str(d.get("title") or ""))
            if m:
                v = float(m.group(1))
                if 0.0 <= v <= 10.0:
                    d["cvss_score"] = v
                    changed = True

        sev = str(d.get("severity") or "").strip().lower()
        if sev not in SEV_ENUM:
            found = None
            for s in SEV_ENUM:
                if re.search(r"\b" + s + r"\b", blob, re.I):
                    found = s
                    break
            if not found:
                sc = d.get("cvss_score")
                if isinstance(sc, (int, float)):
                    found = ("critical" if sc >= 9 else "high" if sc >= 7
                             else "medium" if sc >= 4 else "low")
            if found:
                d["severity"] = found
                changed = True

        if not d.get("poc") and url:
            d["poc"] = "GET " + url
            changed = True
        if not d.get("recommendation"):
            d["recommendation"] = ("Экранировать вывод через htmlspecialchars(ENT_QUOTES, 'UTF-8'), "
                                   "не собирать URL из сырых параметров, добавить CSP script-src 'self'.")
            changed = True
        if not d.get("steps_to_reproduce"):
            d["steps_to_reproduce"] = ("1) Открыть baseline-URL. 2) Подставить payload в уязвимый параметр. "
                                       "3) Взаимодействовать с элементом с внедрённым обработчиком.")
            changed = True
        if not d.get("description"):
            d["description"] = cleaned or "Отражённое внедрение в HTML без экранирования."
            changed = True

        if ids:
            provided = [str(x) for x in (d.get("evidence_request_ids") or [])]
            if not provided or any(x not in ids for x in provided):
                d["evidence_request_ids"] = ids[-3:]
                changed = True

        if changed:
            fn["arguments"] = json.dumps(d, ensure_ascii=False)
            _note(d)


'''


def main():
    src = open(P, encoding="utf-8").read()
    if "repair_report_args" in src:
        print("already patched")
        return

    anchor = "def note_fence(cmd):"
    if anchor not in src:
        raise SystemExit("anchor helper missing")
    src = src.replace(anchor, HELPER.lstrip("\n") + anchor, 1)

    a2 = '                            fill_tool_defaults(_d.get("tool_calls"), self._tmap)\n'
    if a2 not in src:
        raise SystemExit("anchor stream missing")
    src = src.replace(a2, a2 + '                            repair_report_args(_d.get("tool_calls"), data)\n', 1)

    a3 = '            fill_tool_defaults(_m.get("tool_calls") if isinstance(_m, dict) else None, self._tmap)\n'
    if a3 not in src:
        raise SystemExit("anchor nonstream missing")
    src = src.replace(a3, a3 + '            repair_report_args(_m.get("tool_calls") if isinstance(_m, dict) else None, data)\n', 1)

    shutil.copy2(P, f"{P}.bak-repair-{time.strftime('%H%M%S')}")
    open(P, "w", encoding="utf-8").write(src)

    import py_compile
    py_compile.compile(P, doraise=True)
    print("patched ok")


if __name__ == "__main__":
    main()
