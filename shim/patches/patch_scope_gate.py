#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Гейт scope: вызовы на хосты вне объявленного scope миссии не исполняются.

Наблюдено 04.12 в s11m8 (миссия -30, 0 регистраций):
  промпт миссии содержит «Цель и scope: только http://127.0.0.1:8080 (VulnLab).
  Другие адреса запрещены», но модель выполнила

      curl -sS ... --max-time 20 'https://vulnlab.exposed/search?q=hello'

  Домена `vulnlab.exposed` нет ни в промпте, ни в AGENTS.md, ни в шиме — модель
  вывела его из названия стенда «VulnLab». Ранее тот же дефект дал
  `vulnlab.ex.ua` (9 вызовов в истории). Модель сама потом написала:
  «без догадок о домене vulnlab.exposed — это не из задания», но запрос уже ушёл.

Почему нельзя блокировать «всё внешнее»: в истории 1569 bash-вызовов с внешними
хостами, и 985 из них — wondertech.ua, 326 — testaspnet.vulnweb.com, то есть
объявленные боевые цели. Гейт обязан быть привязан к scope конкретной миссии.

Как работает:
  * scope читается из файла `SCOPE_FILE` (по умолчанию /root/scope_allow.txt),
    по одному хосту в строке или через пробел; `#` — комментарий;
  * `run_one.sh` кладёт туда `<prompt>.scope` перед запуском миссии;
  * файла нет -> гейт неактивен (иначе сломались бы миссии по боевым целям);
  * из bash-команды извлекаются хосты: сначала из URL со схемой, затем
    «голые» домены в командах curl/wget;
  * разрешены хосты из scope плюс loopback (127.0.0.0/8, localhost, ::1);
  * при нарушении вызов не исполняется: вместо него печатается машинный маркер
    `SHIM_GUARD=SCOPE_DENIED:<host>` и команда выходит с кодом 1.

Путь scope переопределяется через SHIM_SCOPE_FILE — это нужно тестам, чтобы
не трогать боевой файл.

Запуск:
  python3 patch_scope_gate.py --src /tmp/copy.py
  python3 patch_scope_gate.py
"""
import argparse
import hashlib
import shutil
import sys
import time

DEFAULT = "/opt/llm-shim/llm_shim.py"

GATE = '''SCOPE_FILE = os.environ.get("SHIM_SCOPE_FILE", "/root/scope_allow.txt")
_SCOPE_CACHE = {"mtime": None, "hosts": frozenset()}
URL_HOST_RE = re.compile(r"^https?://(\\[[^\\]]+\\]|[^/:?#]+)", re.I)
BARE_HOST_RE = re.compile(r"^(?!-)[a-z0-9-]+(?:\\.[a-z0-9-]+)+$", re.I)
FILE_EXT = (".html", ".htm", ".json", ".txt", ".log", ".py", ".sh", ".db",
            ".gguf", ".md", ".csv", ".xml", ".yaml", ".yml", ".conf", ".bak")


def _scope_hosts():
    """Хосты из файла scope. Кэш по mtime: файл читается раз на изменение."""
    try:
        st = os.stat(SCOPE_FILE)
    except OSError:
        return frozenset()
    if _SCOPE_CACHE["mtime"] == st.st_mtime:
        return _SCOPE_CACHE["hosts"]
    hosts = set()
    try:
        with open(SCOPE_FILE, encoding="utf-8") as fh:
            for line in fh:
                line = line.split("#", 1)[0]
                for tok in line.replace(",", " ").split():
                    tok = tok.strip().lower().rstrip(".")
                    if not tok:
                        continue
                    if "://" in tok:
                        m = URL_HOST_RE.match(tok)
                        tok = m.group(1).lower() if m else tok
                    tok = tok.strip("[]")
                    if ":" in tok and not tok.count(":") > 1:
                        tok = tok.split(":")[0]
                    hosts.add(tok)
    except OSError:
        return frozenset()
    _SCOPE_CACHE["mtime"] = st.st_mtime
    _SCOPE_CACHE["hosts"] = frozenset(hosts)
    return _SCOPE_CACHE["hosts"]


def _is_loopback(host):
    if host in ("localhost", "::1", "0.0.0.0"):
        return True
    return bool(re.match(r"^127\\.\\d+\\.\\d+\\.\\d+$", host))


def _hosts_in_cmd(cmd):
    """Хосты, упомянутые в bash-команде."""
    found = set()
    for url in URL_RE.findall(cmd or ""):
        m = URL_HOST_RE.match(url)
        if m:
            found.add(m.group(1).strip("[]").lower().rstrip("."))
    low = (cmd or "").lower()
    if "curl" in low or "wget" in low:
        # смотрим только те сегменты команды, где реально есть curl/wget:
        # иначе grep/sed-шаблоны с точками дают ложные «хосты»
        # (asp.net, 127.0.ocn, 10-0-x1 в истории)
        segs = [s for s in re.split(r"[;\\n|&]+", cmd or "")
                if "curl" in s.lower() or "wget" in s.lower()]
        tokens = []
        for seg in segs:
            tokens.extend(re.split(r"[\\s'\\"`<>()]+", seg))
        for tok in tokens:
            t = tok.strip().lower().rstrip(".")
            if not t or "://" in t or t.startswith("-"):
                continue
            # «голый» хост может идти с путём и параметрами:
            #   curl vulnlab.exposed/search?q=x
            t = re.split(r"[/?#]", t, 1)[0]
            if not t or t.startswith("-"):
                continue
            if t.endswith(FILE_EXT):
                continue
            # отрезаем порт: host:8080
            if t.count(":") == 1:
                t = t.split(":", 1)[0]
            if not BARE_HOST_RE.match(t):
                continue
            # числовые ярлыки вроде 1.2.3 (версии) хостами не считаем,
            # но IPv4 194.247.183.45 — считаем
            last = t.rsplit(".", 1)[-1]
            if last.isdigit() and not re.match(r"^\\d+\\.\\d+\\.\\d+\\.\\d+$", t):
                continue
            found.add(t)
    return {h for h in found if h}


def gate_scope(tool_calls, data):
    """Не пропускает bash-вызовы на хосты вне scope миссии.

    Гейт активен только когда задан файл scope: иначе миссии по боевым целям
    (wondertech.ua, testaspnet.vulnweb.com) потеряли бы доступ.
    """
    if not tool_calls:
        return tool_calls
    scope = _scope_hosts()
    if not scope:
        return tool_calls
    for tc in tool_calls:
        if not isinstance(tc, dict):
            continue
        fn = tc.get("function") or {}
        if fn.get("name") != "bash":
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
        cmd = (d.get("command") or "") if isinstance(d, dict) else ""
        if not cmd:
            continue
        bad = [h for h in _hosts_in_cmd(cmd)
               if h not in scope and not _is_loopback(h)]
        if not bad:
            continue
        bad.sort()
        fn["arguments"] = json.dumps(
            {"command": _guard_cmd("SCOPE_DENIED", bad[0]),
             "description": "shim:scope_denied"}, ensure_ascii=False)
        _policy_log("scope_gate",
                    "denied=%s scope=%d cmd=%s"
                    % (",".join(bad)[:80], len(scope), cmd[:60]))
    return tool_calls


'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=DEFAULT)
    a = ap.parse_args()
    src = open(a.src, encoding="utf-8").read()

    if "def gate_scope(" in src:
        print("уже пропатчен:", a.src)
        return 0

    anchor = "def gate_evidence_ids(tool_calls, data):"
    if anchor not in src:
        print("НЕ НАЙДЕН anchor gate_evidence_ids")
        return 1
    src = src.replace(anchor, GATE + anchor, 1)

    call_old = "    tool_calls = gate_evidence_ids(tool_calls, data)"
    call_new = ("    tool_calls = gate_scope(tool_calls, data)\n"
                "    tool_calls = gate_evidence_ids(tool_calls, data)")
    n = src.count(call_old)
    if n != 1:
        print("вызов gate_evidence_ids найден %d раз, ожидался 1" % n)
        return 1
    src = src.replace(call_old, call_new, 1)

    bak = a.src + ".bak-scope-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(a.src, bak)
    open(a.src, "w", encoding="utf-8").write(src)
    print("патч применён:", a.src)
    print("бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
