#!/usr/bin/env python3
"""site_prescan.py — детерминированная разведка одного сайта.

Задача: снять с модели рутину «какие команды запускать». Скрипт делает
ограниченный набор проверок (не более ~45 запросов), ничего не эксплуатирует,
и печатает либо человекочитаемую таблицу, либо JSON с готовыми находками.

    site_prescan.py <url> [--json] [--rate 0.3] [--timeout 15]

Находки описывают только наблюдаемое: версия TLS, наличие заголовков,
доступность путей, поведение методов. Никаких выводов о «серверной
реализации» скрипт не делает.
"""
import argparse
import json
import re
import socket
import ssl
import subprocess
import sys
import time
from urllib.parse import urljoin, urlsplit

SEC_HEADERS = [
    "strict-transport-security",
    "content-security-policy",
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
    "permissions-policy",
]

PROBE_PATHS = [
    ".git/config",
    ".env",
    "backup.zip",
    "admin",
    "login",
    "robots.txt",
    "sitemap.xml",
    "server-status",
    ".well-known/security.txt",
    "web.config",
    "phpinfo.php",
    "debug",
]


UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def http_get(url, timeout, headers=None, method="GET", allow_redirects=True):
    """Один запрос с браузерным TLS-отпечатком, если он доступен.

    curl_cffi лучше проходит Cloudflare, но может отсутствовать; тогда
    используется requests, затем urllib. Интерфейс ответа приводится
    к общему виду: .status_code, .headers, .content, .text.
    """
    hdrs = {"User-Agent": UA}
    hdrs.update(headers or {})
    try:
        from curl_cffi import requests as creq
        r = creq.request(method, url, headers=hdrs, impersonate="chrome124",
                         timeout=timeout, allow_redirects=allow_redirects)
        return r
    except ImportError:
        pass
    try:
        import requests as rq
        return rq.request(method, url, headers=hdrs, timeout=timeout,
                          allow_redirects=allow_redirects)
    except ImportError:
        pass
    import urllib.request
    import urllib.error

    class _Resp:
        def __init__(self, status, headers, body):
            self.status_code = status
            self.headers = headers
            self.content = body
            self.text = body.decode("utf-8", "replace")

    req = urllib.request.Request(url, headers=hdrs, method=method)
    opener = urllib.request.build_opener(
        urllib.request.HTTPRedirectHandler() if allow_redirects
        else urllib.request.HTTPHandler()
    )
    try:
        with opener.open(req, timeout=timeout) as resp:
            return _Resp(resp.status, dict(resp.headers), resp.read())
    except urllib.error.HTTPError as exc:
        return _Resp(exc.code, dict(exc.headers or {}), exc.read())


def tls_versions(host, port=443, timeout=12):
    """Реальный handshake по каждой версии протокола через openssl.

    На OpenSSL 3.x версии 1.0/1.1 выключены политикой безопасности
    (SECLEVEL), поэтому явно просим `DEFAULT@SECLEVEL=0`: иначе проверка
    врёт «версия не принимается», хотя сервер её принимает.
    """
    out = {}
    for name, flag in (("tls1.0", "-tls1"), ("tls1.1", "-tls1_1"),
                       ("tls1.2", "-tls1_2"), ("tls1.3", "-tls1_3")):
        cmd = (
            f"echo | timeout {timeout} openssl s_client -connect {host}:{port} "
            f"-servername {host} {flag} -cipher 'DEFAULT@SECLEVEL=0' 2>/dev/null"
        )
        try:
            p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout + 5)
            body = p.stdout
        except subprocess.TimeoutExpired:
            out[name] = {"accepted": False, "reason": "timeout"}
            continue
        newm = re.search(r"New,\s*(TLSv[\d.]+),\s*Cipher is\s*(\S+)", body)
        proto = re.search(r"^\s*Protocol\s*:\s*(\S+)", body, re.M)
        cipher = re.search(r"^\s*Cipher\s*:\s*(\S+)", body, re.M)
        verify = re.search(r"Verify return code:\s*(\d+)", body)
        if newm:
            accepted = newm.group(2) not in ("(NONE)", "NONE")
            proto_s, cipher_s = newm.group(1), newm.group(2)
        else:
            proto_s = proto.group(1) if proto else None
            cipher_s = cipher.group(1) if cipher else None
            accepted = bool(proto_s and proto_s not in ("NONE", "")) and bool(
                cipher_s and cipher_s not in ("NONE", "")
            )
        out[name] = {
            "accepted": accepted,
            "protocol": proto_s,
            "cipher": cipher_s,
            "verify": verify.group(1) if verify else None,
        }
    return out


def cert_info(host, port=443, timeout=12):
    cmd = (
        f"echo | timeout {timeout} openssl s_client -connect {host}:{port} "
        f"-servername {host} 2>/dev/null | openssl x509 -noout -subject -issuer -dates -ext subjectAltName"
    )
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout + 5)
        txt = p.stdout
    except subprocess.TimeoutExpired:
        return {}
    info = {}
    for key, pat in (("subject", r"subject=(.+)"), ("issuer", r"issuer=(.+)"),
                     ("not_before", r"notBefore=(.+)"), ("not_after", r"notAfter=(.+)")):
        m = re.search(pat, txt)
        if m:
            info[key] = m.group(1).strip()
    m = re.search(r"DNS:([^\s,]+(?:,\s*DNS:[^\s,]+)*)", txt)
    if m:
        info["san"] = [x.strip() for x in m.group(1).replace("DNS:", "").split(",")]
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", default=None, help="записать JSON в файл")
    ap.add_argument("--rate", type=float, default=0.3, help="пауза между запросами, сек")
    ap.add_argument("--evidence", type=int, default=0, metavar="N",
                    help="собрать улики по N главным находкам и напечатать payload")
    ap.add_argument("--timeout", type=int, default=15)
    args = ap.parse_args()

    url = args.url if args.url.startswith(("http://", "https://")) else "https://" + args.url
    url = url.rstrip("/")
    u = urlsplit(url)
    host = u.hostname
    if not host:
        print(f"ERROR: не разобрать хост из {url!r}")
        return 2

    findings = []
    observed = {}

    def add(fid, title, severity, cwe, cvss, evidence_url, note, evidence_kind):
        findings.append({
            "id": fid, "title": title, "severity": severity, "cwe": cwe,
            "cvss": cvss, "evidence_url": evidence_url, "note": note,
            "evidence_kind": evidence_kind,
        })

    # 1. Базовая страница
    try:
        r = http_get(url, args.timeout)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: не удалось получить {url}: {exc}")
        return 2
    time.sleep(args.rate)
    observed["home"] = {"status": r.status_code, "bytes": len(r.content)}
    hdrs = {k.lower(): v for k, v in r.headers.items()}
    observed["server"] = hdrs.get("server")
    body = r.text

    # 2. HTTP -> HTTPS
    if u.scheme == "https":
        try:
            rh = http_get("http://" + u.netloc + (u.path or "/"), args.timeout, allow_redirects=False)
            time.sleep(args.rate)
            loc = rh.headers.get("location", "")
            observed["http_redirect"] = {"status": rh.status_code, "location": loc}
            if rh.status_code not in (301, 302, 307, 308) or not loc.startswith("https://"):
                add("no_https_redirect", "HTTP не перенаправляет на HTTPS", "medium",
                    "CWE-319", 5.3, f"http://{u.netloc}/",
                    f"HTTP вернул {rh.status_code}, Location={loc!r}", "single")
        except Exception as exc:  # noqa: BLE001
            observed["http_redirect"] = {"error": str(exc)}

    # 3. Заголовки безопасности
    present = [h for h in SEC_HEADERS if h in hdrs]
    missing = [h for h in SEC_HEADERS if h not in hdrs]
    observed["security_headers_present"] = present
    observed["security_headers_missing"] = missing
    if "strict-transport-security" in missing:
        add("missing_hsts", "Отсутствует HSTS (Strict-Transport-Security)", "low", "CWE-319", 3.7,
            url + "/", "Заголовок strict-transport-security отсутствует в ответе", "single")
    frame_missing = [h for h in missing if h in ("content-security-policy", "x-frame-options", "x-content-type-options")]
    if frame_missing:
        add("missing_headers", "Отсутствуют заголовки защиты (CSP/X-Frame-Options/X-Content-Type-Options)",
            "low", "CWE-693", 3.1, url + "/",
            "Отсутствуют: " + ", ".join(sorted(missing)), "single")

    # 4. TLS
    tls = tls_versions(host, timeout=args.timeout)
    observed["tls"] = tls
    legacy = [k for k, v in tls.items() if v.get("accepted") and k in ("tls1.0", "tls1.1")]
    if legacy:
        ciphers = sorted({tls[k].get("cipher") for k in legacy if tls[k].get("cipher")})
        add("legacy_tls", "Принимаются устаревшие версии TLS: " + ", ".join(legacy), "medium",
            "CWE-327", 3.7, f"https://{host}/",
            "Handshake прошёл: " + "; ".join(f"{k}={tls[k].get('cipher')}" for k in legacy)
            + f"; cipher(s): {', '.join(ciphers)}", "tls")
    observed["cert"] = cert_info(host, timeout=args.timeout)

    # 5. Пути
    base_bytes = observed["home"]["bytes"]
    base_status = observed["home"]["status"]
    path_rows = []
    for p in PROBE_PATHS:
        target = urljoin(url + "/", p)
        try:
            rp = http_get(target, args.timeout)
        except Exception as exc:  # noqa: BLE001
            path_rows.append({"path": p, "error": str(exc)[:80]})
            continue
        time.sleep(args.rate)
        row = {"path": p, "status": rp.status_code, "bytes": len(rp.content)}
        path_rows.append(row)
        if rp.status_code in (200, 401, 403) and not (rp.status_code == 200 and len(rp.content) == base_bytes and base_status == 200):
            if p not in ("robots.txt",):
                add("exposed_" + p.replace("/", "_").replace(".", "_"),
                    f"Доступен служебный путь /{p} ({rp.status_code})", "info", "CWE-200", 0.0,
                    target, f"HTTP {rp.status_code}, {len(rp.content)} Б", "single")
    observed["paths"] = path_rows

    # 6. Методы
    methods = {}
    for m in ("OPTIONS", "TRACE", "PUT", "DELETE"):
        try:
            rm = http_get(url + "/", args.timeout, method=m)
            methods[m] = rm.status_code
        except Exception as exc:  # noqa: BLE001
            methods[m] = f"err:{str(exc)[:40]}"
        time.sleep(args.rate)
    observed["methods"] = methods
    if methods.get("TRACE") == 200:
        add("trace_enabled", "Включён метод TRACE", "low", "CWE-16", 3.1, url + "/",
            "TRACE вернул 200", "single")

    # 7. Подмена Host
    try:
        rhost = http_get(url + "/", args.timeout, headers={"Host": "evil.example"})
        time.sleep(args.rate)
        observed["host_spoof"] = {"status": rhost.status_code, "bytes": len(rhost.content)}
        if rhost.status_code == 200 and "evil.example" in rhost.text:
            add("host_reflection", "Значение Host отражается в ответе", "low", "CWE-20", 3.7,
                url + "/", "Ответ содержит evil.example при подмене Host", "single")
    except Exception as exc:  # noqa: BLE001
        observed["host_spoof"] = {"error": str(exc)[:80]}

    # 8. Разметка: формы и внешние скрипты без SRI
    forms = len(re.findall(r"<form\b", body, re.I))
    inputs = len(re.findall(r"<input\b", body, re.I))
    ext_hosts = sorted(set(re.findall(r"https?://([a-z0-9._-]+)", body, re.I)))
    scripts = re.findall(r"<script[^>]+src=[\"']([^\"']+)[\"'][^>]*>", body, re.I)
    no_sri = [s for s in scripts if "integrity=" not in s.lower() and s.startswith("http")]
    observed["forms"] = forms
    observed["inputs"] = inputs
    observed["external_hosts"] = ext_hosts[:25]
    observed["external_scripts_without_sri"] = no_sri[:10]
    if no_sri:
        add("missing_sri", "Внешние скрипты без Subresource Integrity", "info", "CWE-353", 0.0,
            url + "/", "Без integrity: " + ", ".join(no_sri[:5]), "single")

    # Улики и готовый payload: снимает с модели разбор вывода скрипта.
    registration = []
    if args.evidence > 0 and findings:
        order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
        ranked = sorted(findings, key=lambda f: (order.get(f["severity"], 9), -float(f["cvss"] or 0)))
        ingest_url = None
        try:
            sys.path.insert(0, "/root")
            from evid_single import ingest_url  # noqa: F811
        except Exception as exc:  # noqa: BLE001
            print(f"EVID_IMPORT_FAILED: {exc}")
        for f in ranked[:args.evidence]:
            if ingest_url is None:
                break
            ev = ingest_url(f["evidence_url"])
            f["evidence"] = ev
            ids = ev.get("ids") or []
            if ids:
                registration.append({
                    "title": f["title"],
                    "description": f["note"] + f". Хост: {host}.",
                    "severity": f["severity"],
                    "cvss_score": f["cvss"],
                    "cwe_id": f["cwe"],
                    "poc": "См. evidence_url: " + f["evidence_url"],
                    "evidence_request_ids": ids[:1],
                    "steps_to_reproduce": [
                        "Выполнить запрос " + f["evidence_url"],
                        "Проверить: " + f["note"],
                    ],
                })

    result = {
        "target": url,
        "host": host,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "observed": observed,
        "findings": findings,
        "registration": registration,
    }

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2, ensure_ascii=False)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    print(f"target {url}  host {host}")
    print(f"home   {observed['home']['status']}  {observed['home']['bytes']} B  server={observed.get('server')}")
    print(f"http->https {observed.get('http_redirect')}")
    print(f"sec headers present: {present or '-'}   missing: {missing or '-'}")
    print("tls    " + "  ".join(f"{k}={'OK' if v.get('accepted') else 'no'}" for k, v in tls.items()))
    print("paths  " + "  ".join(f"{r.get('path')}={r.get('status')}" for r in path_rows))
    print(f"methods {methods}")
    print(f"forms {forms} inputs {inputs} ext_hosts {len(ext_hosts)} no_sri {len(no_sri)}")
    print(f"FINDINGS {len(findings)}")
    for f in findings:
        print(f"  [{f['severity']}] {f['id']}: {f['title']}")
        print(f"      note: {f['note']}")
        print(f"      evidence_url: {f['evidence_url']}")
    if registration:
        print("REGISTRATION_PAYLOAD (один вызов report_vulnerability на элемент):")
        print(json.dumps(registration, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
