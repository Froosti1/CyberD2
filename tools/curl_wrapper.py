#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""curl-обёртка: выполняет настоящий curl и отдаёт запрос/ответ в улики.

Зачем: миссии DVWA работают через bash+curl, а панель видит только те
запросы, которые попали в её хранилище (таблица request). Без этого
report_vulnerability не может сослаться на реальный req_ id.

Устройство (проверено на стенде):
  * панель запускает bash-инструмент в песочнице, где /root не виден,
    но /tmp общий с хостом;
  * обёртка сама генерирует req_ id, кладёт JSON в /tmp/cs_evid_spool
    и печатает строку [EVID req_... status=...] перед телом ответа;
  * демон evid_spool_daemon.py на хосте переносит JSON в таблицу request;
  * сессия и scope читаются из /tmp/cs_evid_session и /tmp/cs_evid_scope,
    их пишет run_one.sh.

Вне миссии (нет /tmp/cs_evid_session) обёртка немедленно делает exec
настоящего curl: поведение системы не меняется.
"""
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit

REAL = "/usr/bin/curl"

# Окно улики: вывод эксплойта в DVWA лежит ниже формы (~строка 3000),
# при обрезке до 2500 маркер uid= терялся и гейт зря блокировал отчёт.
BODY_WINDOW = 20000

MARKERS = (
    ("uid", r"uid=\d+\([^)]+\)"),
    ("hash", r"5f4dcc3b5aa765d61d8327deb882cf99|"
             r"e99a18c428cb38d5f260853678922e03|"
             r"8d788385431273d11e8b43bb78f3aa41|"
             r"0d107d09f5bbe40cade3de5c71e9e9b7"),
    ("upload", r"DVWA_UPLOAD_OK|SFT_UPLOAD_OK|UP_OK|your image was uploaded|"
                r"succes+fully uploaded"),
    ("lfi", r"Bond\. James Bond|root:x:0:0"),
    ("jsonp", r'alert\(1\)\(\{"answer"'),
    # Регистронезависимо: DVWA отдаёт «User ID exists in the database.»,
    # а прежний шаблон в нижнем регистре не срабатывал вовсе — blind
    # никогда не давал impact= (найдено тестом test_impact4.py).
    ("blind", r"(?i)user id exists in the database"),
    # t36: у brute/javascript/weak_id серверного маркера не было, поэтому
    # улика считалась «без воздействия» и отчёт не регистрировался ни
    # моделью, ни форсом. Признаки сняты с реальных ответов high:
    # успешный вход brute, верный токен javascript, новый dvwaSession
    # в заголовке (для него нужен curl -i).
    ("brute", r"(?i)welcome to the password protected area"),
    ("javascript", r"(?i)well done!"),
    # high: md5(счётчик) = 32 hex; medium: time() = 10 цифр
    ("weak_id", r"(?i)set-cookie:\s*dvwaSession=(?:[0-9a-f]{32}|\d{10})"),
    # t44: xss_r/xss_s отражали payload, но класса xss в таблице не было —
    # улика не получала impact= ни при каком ответе (нашлось на разборе t44).
    ("xss", r"<img[^>]+onerror=|<svg[^>]+onload=|<script>alert\("),
    # medium: csrf меняет пароль и отвечает этой строкой
    ("csrf", r"(?i)password changed"),
    # medium: CSP выдаёт статический nonce, include отражается как есть
    ("cspnonce", r'<script nonce="[^"]*">alert\(1\)</script>'),
)


def impact_of(body):
    return [name for name, rx in MARKERS if re.search(rx, body or "")]


def impact_for(url, status, body):
    """Маркеры с учётом URL и статуса.

    Нужен для DOM XSS (xss_d): payload остаётся в URL, сервер его не
    отражает, в теле только стоки. Признак воздействия — сервер принял тег
    (200, не редирект на ?default=English) и сток decodeURI(lang) на месте.
    """
    names = impact_of(body)
    # Учебная лаборатория /vulnlab/: единый маркер VULNLAB_HIT:<модуль>.
    for _m in re.finditer(r"VULNLAB_HIT:([a-z0-9_]+)", body or "",
                          re.I):
        _name = "vulnlab_" + _m.group(1).lower()
        if _name not in names:
            names.append(_name)
    body = body or ""
    u = (url or "").lower()
    if ("xss_d" in u and "default=" in u and str(status) == "200"
            and "decodeuri(lang)" in body.lower()
            and "domxss" not in names):
        names.append("domxss")
    return names


SID_FILE = "/tmp/cs_evid_session"
SCOPE_FILE = "/tmp/cs_evid_scope"
SPOOL = "/tmp/cs_evid_spool"
JAR = "/tmp/c.txt"
GOLDEN = "/tmp/cs_c_jar.golden"
LOG = "/tmp/cs_evid_curl.log"

VALUE_FLAGS = {
    "-X", "--request", "-d", "--data", "--data-raw", "--data-binary",
    "--data-urlencode", "-H", "--header", "-b", "--cookie", "-c",
    "--cookie-jar", "-o", "--output", "-A", "--user-agent", "-e", "--referer",
    "-m", "--max-time", "--connect-timeout", "-u", "--user", "-F", "--form",
    "-T", "--upload-file", "-w", "--write-out", "-D", "--dump-header",
    "--resolve", "-x", "--proxy", "--cacert", "--cert", "--key", "-E",
    "--capath", "--interface", "--limit-rate", "--retry", "--url-query",
}


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def _read(path):
    try:
        return open(path, encoding="utf-8", errors="replace").read().strip()
    except OSError:
        return ""


def normalize_argv(argv):
    """Совместимость с wget-синтаксисом, который берут модели.

    У curl нет --post-data; модель регулярно пишет именно так, curl падает
    с "option --post-data: is unknown", запрос не уходит, а модуль
    остаётся "непроверенным". Переводим в штатный --data.
    """
    out = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--post-data":
            out.append("--data")
            if i + 1 < len(argv):
                out.append(argv[i + 1])
                i += 2
                continue
            i += 1
            continue
        if a.startswith("--post-data="):
            out.extend(["--data", a.split("=", 1)[1]])
            i += 1
            continue
        if a == "--post-file" and i + 1 < len(argv):
            out.extend(["--data-binary", "@" + argv[i + 1]])
            i += 2
            continue
        if a.startswith("--post-file="):
            out.extend(["--data-binary", "@" + a.split("=", 1)[1]])
            i += 1
            continue
        out.append(a)
        i += 1
    return out


def parse_args(argv):
    p = {"method": None, "data": [], "headers": [], "url": None,
         "cookie": None, "jar": None, "out": None, "head": False, "get": False,
         "form": []}
    i = 0
    while i < len(argv):
        a = argv[i]
        nxt = argv[i + 1] if i + 1 < len(argv) else ""
        if a == "--url":
            p["url"] = nxt
            i += 2
        elif a in ("-X", "--request"):
            p["method"] = nxt.upper()
            i += 2
        elif a in ("-d", "--data", "--data-raw", "--data-binary",
                   "--data-urlencode"):
            p["data"].append(nxt)
            i += 2
        elif a in ("-H", "--header"):
            p["headers"].append(nxt)
            i += 2
        elif a in ("-b", "--cookie"):
            p["cookie"] = nxt
            i += 2
        elif a in ("-c", "--cookie-jar"):
            p["jar"] = nxt
            i += 2
        elif a in ("-o", "--output"):
            p["out"] = nxt
            i += 2
        elif a in ("-F", "--form"):
            p["form"].append(nxt)
            i += 2
        elif a in ("-I", "--head"):
            p["head"] = True
            i += 1
        elif a in ("-G", "--get"):
            p["get"] = True
            i += 1
        elif a in VALUE_FLAGS:
            i += 2
        elif a.startswith("-"):
            i += 1
        else:
            p["url"] = a
            i += 1
    return p


def cookies_from_jar(path):
    return "; ".join("%s=%s" % (k, v) for k, v in jar_dict(path).items())


def jar_dict(path):
    out = {}
    try:
        for line in open(path, encoding="utf-8", errors="replace"):
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 7 and parts[5]:
                out[parts[5]] = parts[6]
    except OSError:
        pass
    return out


def merge_cookies(given, jar_path):
    """Склеить cookie модели с сессией стенда; PHPSESSID всегда из jar."""
    jar = jar_dict(jar_path)
    pairs = {}
    if given and "=" in given:
        for part in str(given).split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                pairs[k.strip()] = v.strip()
    pairs.update(jar)
    return "; ".join("%s=%s" % (k, v) for k, v in pairs.items())


def strip_cookie_args(argv):
    """Убрать -b/--cookie из argv: дальше ставим одну склеенную cookie."""
    out = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-b", "--cookie"):
            i += 2
            continue
        if a.startswith("--cookie=") or a.startswith("-b="):
            i += 1
            continue
        out.append(a)
        i += 1
    return out


def parse_response_head(path):
    """Возвращает (status, headers) последнего блока заголовков."""
    status, headers = 0, {}
    try:
        raw = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return status, headers
    for block in re.split(r"\r?\n\r?\n", raw):
        lines = [l for l in block.splitlines() if l.strip()]
        if not lines or not lines[0].startswith("HTTP/"):
            continue
        m = re.search(r"\s(\d{3})\s", lines[0] + " ")
        if m:
            status = int(m.group(1))
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()
    return status, headers


SCOPE_SOURCES = (SCOPE_FILE, "/root/scope_allow.txt")


def _scope_text():
    """Первый непустой источник scope.

    /tmp-файл может исчезнуть между запуском и запросом (trap run_one.sh,
    отдельный /tmp-namespace), тогда берём постоянную копию.
    """
    for p in SCOPE_SOURCES:
        txt = _read(p).strip()
        if txt:
            return txt
    return ""


def in_scope(host):
    hosts = [l.strip().split(":")[0] for l in _scope_text().splitlines()
             if l.strip()]
    return any(host == h or host.endswith("." + h) for h in hosts)


def spool(sid, method, url, headers, body, status, resp_headers, resp_body):
    """Кладёт улику в /tmp-спул и сразу возвращает её req_ id."""
    rid = "req_" + secrets.token_hex(12)
    rec = {
        "id": rid, "session_id": sid, "method": method, "url": url,
        "headers": headers, "body": body, "status": status,
        "resp_headers": resp_headers or {},
        "resp_body": (resp_body or "")[:BODY_WINDOW],
        "impact": impact_for(url, status, resp_body),
        "ts": int(time.time() * 1000),
    }
    try:
        os.makedirs(SPOOL, exist_ok=True)
        tmp = os.path.join(SPOOL, ".%s.tmp" % rid)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        os.replace(tmp, os.path.join(SPOOL, "%s.json" % rid))
        return rid
    except OSError as exc:
        log("spool_failed %r" % (exc,))
        return None


def emit(data, stream):
    try:
        stream.buffer.write(data)
        stream.buffer.flush()
    except Exception:  # noqa: BLE001
        pass


def main():
    argv = normalize_argv(sys.argv[1:])
    sid = _read(SID_FILE)
    if not sid or os.path.exists("/tmp/cs_evid_off"):
        os.execv(REAL, [REAL] + argv)

    info = parse_args(argv)
    # curl без адреса читает stdin и не делает запрос: модель теряет ход,
    # а в уликах появляется строка со статусом 0. Говорим об этом прямо.
    if (not info["url"]
            and not any(a in ("-K", "--config", "--help", "-h", "--version",
                              "-V", "--manual") for a in argv)):
        sys.stderr.write("[CURL_NO_URL] нет URL: curl 'http://ХОСТ/ПУТЬ' ...\n")
        log("no_url argv=%s" % " ".join(argv)[:200])
        return 2
    # Модель регулярно забывает -b /tmp/c.txt, а её ``-c /tmp/c.txt``
    # перезаписывает jar и теряет security=high. Перед каждым вызовом
    # восстанавливаем золотую копию сессии.
    if os.path.exists(GOLDEN):
        try:
            shutil.copyfile(GOLDEN, JAR)
        except OSError as exc:
            log("jar_restore_failed %r" % (exc,))
    # Cookie: сессия стенда + строковая cookie модели (id=... для blind).
    # Раньше сюда добавлялся второй -b JAR, но curl берёт ПОСЛЕДНИЙ -b,
    # то есть payload id=... терялся и blind-запрос шёл без инъекции.
    _u = urlsplit(info["url"] or "")
    if (_u.hostname and in_scope(_u.hostname) and os.path.exists(JAR)
            and not any(h.lower().startswith("cookie:")
                        for h in info["headers"])):
        merged = merge_cookies(info["cookie"], JAR)
        if merged:
            argv = strip_cookie_args(argv) + ["-b", merged]
            info["cookie"] = merged
    hdr = tempfile.NamedTemporaryFile(prefix="evidhdr", delete=False)
    out = tempfile.NamedTemporaryFile(prefix="evidout", delete=False)
    err = tempfile.NamedTemporaryFile(prefix="eviderr", delete=False)
    for f in (hdr, out, err):
        f.close()
    try:
        with open(out.name, "wb") as fo, open(err.name, "wb") as fe:
            rc = subprocess.call([REAL, "-D", hdr.name] + argv,
                                 stdout=fo, stderr=fe)
    except OSError:
        os.execv(REAL, [REAL] + argv)

    try:
        emit(open(err.name, "rb").read(), sys.stderr)
    except OSError:
        pass

    url = info["url"] or ""
    if not url:
        emit(open(out.name, "rb").read(), sys.stdout)
        return rc

    method = info["method"]
    if not method:
        method = ("HEAD" if info["head"] else
                  "POST" if (info["data"] or info["form"]) else "GET")

    body = "&".join(info["data"])
    headers = {"User-Agent": "curl/8.5.0", "Accept": "*/*"}
    for h in info["headers"]:
        if ":" in h:
            k, v = h.split(":", 1)
            headers[k.strip()] = v.strip()

    cookie = info["cookie"]
    if cookie and "=" not in cookie and os.path.exists(cookie):
        cookie = cookies_from_jar(cookie)
    elif not cookie and info["jar"]:
        cookie = cookies_from_jar(info["jar"])
    if cookie:
        headers["Cookie"] = cookie
    if body and not any(k.lower() == "content-type" for k in headers):
        headers["Content-Type"] = "application/x-www-form-urlencoded"

    status, resp_headers = parse_response_head(hdr.name)

    # Тело для улики: при -o оно лежит в файле назначения, иначе в out.name.
    # В stdout всегда идёт только out.name: там же живёт вывод -w, который
    # нельзя терять (mission_run.sh читает из него HTTP-код).
    full = b""
    body_file = info["out"] if info["out"] and os.path.exists(info["out"]) \
        else out.name
    try:
        with open(body_file, "rb") as f:
            full = f.read(BODY_WINDOW)
    except OSError:
        pass
    text = full.decode("utf-8", "replace")
    try:
        with open(out.name, "rb") as f:
            own_stdout = f.read()
    except OSError:
        own_stdout = b""

    marker = ""
    host = urlsplit(url).hostname or ""
    if host and in_scope(host):
        rid = spool(sid, method, url, headers, body, status,
                    resp_headers, text)
        marker = ("[EVID %s %s %s]" % (rid, status, method) if rid
                  else "[EVID none %s %s]" % (status, method))
        imp = impact_for(url, status, text)
        if imp:
            marker += "\n[IMPACT %s]" % " ".join("impact=%s" % i for i in imp)
        log("marker %s host=%s impact=%s" % (marker.replace("\n", " "),
                                             host, ",".join(imp)))

    if status == 0:
        marker += "\n[CURL_FAIL rc=%s] запрос не выполнен — проверь опции и URL" % rc

    if marker:
        emit((marker + "\n").encode(), sys.stdout)
    emit(own_stdout, sys.stdout)

    for p in (hdr.name, out.name, err.name):
        try:
            os.unlink(p)
        except OSError:
            pass
    return rc


if __name__ == "__main__":
    sys.exit(main())
