#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add a measure-hint to the existing policy: give the exact evidence command.

Observed failure (twice, on different targets): the agent measures properly
(several `code=/size=` pairs in tool output), then invents an argument that does
not exist — `evidence_ingest.py --dir /root/engagements/...` — receives empty
output and abandons the mission. It never reaches report_vulnerability, so the
finding is lost even though the vulnerability was proven in the transcript.

The existing gate only arms once ids exist, which cannot happen if the agent
cannot form the call. This patch closes that gap: when measurements are present
but no ids are, the shim appends one system message with the exact command,
substituting the two most recent URLs taken from the agent's own bash history.

Nothing is fabricated: the URLs are read from the agent's commands, and the
session id is resolved by the wrapper, not by the model.
"""
import argparse
import datetime
import shutil
import sys

SHIM = "/opt/llm-shim/llm_shim.py"
MARK = "[[MEASURE-HINT]]"
CALL_SITE = "    _check_stagnation(msgs)\n    _maybe_evidence_hint(data, msgs)"

HELPER = '''
MEASURE_MARK = "[[MEASURE-HINT]]"
URL_RE = re.compile(r"https?://[^\\s'\\"<>]+")


def _recent_urls(msgs, limit=6):
    """URLs the agent actually requested, most recent last, deduplicated."""
    seen = []
    for m in msgs:
        if not isinstance(m, dict):
            continue
        blob = json.dumps(m.get("tool_calls") or [], ensure_ascii=False)
        blob += " " + str(m.get("content") or "")
        for url in URL_RE.findall(blob):
            url = url.rstrip(").,;\\"")
            if url not in seen:
                seen.append(url)
    return seen[-limit:]


def _maybe_measure_hint(data, msgs):
    """Give the exact evidence command once measurements exist but ids do not."""
    if not data.get("tools"):
        return
    measured, ids_present = 0, False
    for m in msgs[-24:]:
        if not isinstance(m, dict) or m.get("role") != "tool":
            continue
        body = str(m.get("content") or "")
        if "code=" in body and "size=" in body:
            measured += 1
        if "req_" in body:
            ids_present = True
    if measured < 2 or ids_present:
        return
    for m in msgs:
        if isinstance(m, dict) and MEASURE_MARK in str(m.get("content") or ""):
            return
    urls = _recent_urls(msgs)
    if len(urls) < 1:
        return
    baseline = urls[0]
    exploit = urls[-1] if len(urls) > 1 else urls[0]
    msgs.append({"role": "system", "content": (
        MEASURE_MARK + "\\n"
        "Замеры уже сделаны, но улики в панель не отправлены, поэтому находку "
        "нельзя зарегистрировать. Выполни ровно одну команду, подставив адреса "
        "из своих же запросов:\\n"
        "/root/evid.sh '" + baseline + "' '" + exploit + "' error\\n"
        "Она сама подставит session id, снимет baseline и exploit и напечатает "
        "id вида req_... . Аргумента --dir у скрипта нет. После успешного вывода "
        "вызови report_vulnerability один раз, указав эти id в "
        "evidence_request_ids.")})


'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shim", default=SHIM)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    src = open(a.shim, encoding="utf-8").read()
    if MARK in src:
        print("уже применено")
        return 0
    if CALL_SITE not in src:
        print("не найдена точка вызова в apply_policy")
        return 1
    if "import re" not in src:
        src = src.replace("import json", "import json\nimport re", 1)

    anchor = "def apply_policy(data):"
    if anchor not in src:
        print("не найдена apply_policy")
        return 1

    out = src.replace(anchor, HELPER.lstrip("\n") + anchor, 1)
    out = out.replace(CALL_SITE,
                      "    _check_stagnation(msgs)\n    _maybe_measure_hint(data, msgs)\n"
                      "    _maybe_evidence_hint(data, msgs)", 1)

    if out.index("def _maybe_measure_hint") > out.index("_maybe_measure_hint(data, msgs)"):
        print("порядок вставки неверен")
        return 1

    if a.dry_run:
        print("DRY RUN OK: правка применима")
        return 0

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(a.shim, a.shim + ".bak-measure-" + stamp)
    open(a.shim, "w", encoding="utf-8").write(out)
    print("применено, бэкап .bak-measure-%s" % stamp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
