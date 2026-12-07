#!/usr/bin/env python3
"""Patch /opt/axmcp/server.py to match the verified Acunetix 13 behaviour.

Fixes:
  1. one shared cookie jar (the API needs ui_session next to X-Auth)
  2. login: sha256(password), logout_previous, token from the X-Auth header
  3. scan start: POST /api/v1/scans with target_id+profile_id+schedule,
     scan_id taken from the Location header
  4. report: schema {template_id, source{list_type,id_list}}, poll until the
     job completes, then download the URL the API returns for the format
"""
import os
import shutil
import sys
import time

PATH = "/opt/axmcp/server.py"
BACKUP_DIR = "/root/backup"

NEW_IMPORTS = "import hashlib\nimport http.cookiejar\n"

NEW_CLIENT = '''COOKIE_JAR = http.cookiejar.CookieJar()
DEFAULT_PROFILE = "11111111-1111-1111-1111-111111111111"


def _opener(conf):
    ctx = ssl.create_default_context()
    if conf["insecure"]:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(COOKIE_JAR),
        urllib.request.HTTPSHandler(context=ctx))


def ax_api(path, method="GET", body=None, timeout=60, raw=False, conf=None,
           with_headers=False):
    conf = conf or ax_conf()
    if not conf["url"]:
        raise AxError(
            "Acunetix is not configured. Write /root/.ax.env with AX_URL and AX_KEY "
            "(Acunetix -> Settings -> Profile -> API Key) or AX_USER/AX_PASS. "
            "Without a licensed instance use nuclei + wapiti + playbook_run instead."
        )
    if not (conf["key"] or conf["token"] or (conf["user"] and conf["pass"])):
        raise AxError("AX_KEY (preferred) or AX_USER/AX_PASS missing in /root/.ax.env")
    url = conf["url"] + path
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    auth = conf["token"] or conf["key"]
    if not auth and conf["user"] and conf["pass"]:
        auth = ax_login(conf)
    headers["X-Auth"] = auth
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = _opener(conf)
    try:
        with opener.open(req, timeout=timeout) as resp:
            payload = resp.read()
            hdrs = dict(resp.headers)
            if raw:
                return (resp.status, payload, hdrs) if with_headers else (resp.status, payload)
            if not payload:
                result = {}
            else:
                try:
                    result = json.loads(payload.decode("utf-8", "replace"))
                except Exception:
                    result = {"raw": payload[:2000].decode("utf-8", "replace")}
            return (resp.status, result, hdrs) if with_headers else (resp.status, result)
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:600].decode("utf-8", "replace")
        raise AxError("HTTP %s on %s %s: %s" % (exc.code, method, path, detail))
    except urllib.error.URLError as exc:
        raise AxError("cannot reach Acunetix at %s: %s" % (conf["url"], exc.reason))


'''

NEW_LOGIN = '''def ax_login(conf):
    if not (conf.get("user") and conf.get("pass")):
        raise AxError("AX_USER/AX_PASS missing in /root/.ax.env")
    body = json.dumps({"email": conf["user"],
                       "password": hashlib.sha256(conf["pass"].encode("utf-8")).hexdigest(),
                       "remember_me": True,
                       "logout_previous": True}).encode("utf-8")
    req = urllib.request.Request(conf["url"] + "/api/v1/me/login", data=body,
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    try:
        with _opener(conf).open(req, timeout=60) as resp:
            token = resp.headers.get("X-Auth", "")
            payload = resp.read()
    except urllib.error.HTTPError as exc:
        raise AxError("login failed: HTTP %s %s"
                      % (exc.code, exc.read()[:300].decode("utf-8", "replace")))
    except Exception as exc:
        raise AxError("login failed: %r" % (exc,))
    if not token:
        try:
            token = json.loads(payload.decode("utf-8")).get("token", "")
        except Exception:
            token = ""
    if not token:
        raise AxError("login returned no token")
    conf["token"] = token
    return token


'''

NEW_SCAN_START = '''def tool_scan_start(args):
    target_id = args.get("target_id")
    url = (args.get("url") or "").strip()
    if not target_id:
        if not url:
            raise AxError("either url or target_id is required")
        target_id = _resolve_target(url)
    if not target_id:
        raise AxError("could not resolve a target_id for %s" % url)
    profile_id = args.get("profile_id") or DEFAULT_PROFILE
    body = {"target_id": target_id, "profile_id": profile_id}
    if args.get("schedule") is not False:
        body["schedule"] = {"disable": False,
                            "start_date": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())}
    code, data, hdrs = ax_api("/api/v1/scans", "POST", body, with_headers=True)
    scan_id = data.get("scan_id") if isinstance(data, dict) else None
    if not scan_id:
        loc = hdrs.get("Location") or hdrs.get("location") or ""
        if "/scans/" in loc:
            scan_id = loc.rstrip("/").split("/")[-1]
    if not scan_id:
        _, listing = ax_api("/api/v1/scans?l=20")
        for row in (listing.get("scans") or []):
            if row.get("target_id") == target_id:
                scan_id = row.get("scan_id")
                break
    if not scan_id:
        raise AxError("scan accepted (http %s) but no scan_id was returned" % code)
    return {"text": "http %s\\ntarget_id: %s\\nprofile_id: %s\\nscan_id: %s\\n"
                    "next: acunetix_scan_status(scan_id) until completed, then acunetix_vulns(scan_id)"
                    % (code, target_id, profile_id, scan_id)}


'''

NEW_REPORT = '''def tool_report(args):
    scan_id = args.get("scan_id")
    if not scan_id:
        raise AxError("scan_id is required")
    fmt = (args.get("format") or "pdf").lower()
    if fmt == "htm":
        fmt = "html"
    host = slug(args.get("host") or scan_id)
    outdir = os.path.join(ENGAGEMENTS, host, "acunetix")
    os.makedirs(outdir, exist_ok=True)
    template = args.get("template_id") or DEFAULT_PROFILE
    body = {"template_id": template,
            "source": {"list_type": "scans", "id_list": [scan_id]}}
    code, data, hdrs = ax_api("/api/v1/reports", "POST", body, timeout=120,
                              with_headers=True)
    report_id = data.get("report_id") if isinstance(data, dict) else None
    if not report_id:
        loc = hdrs.get("Location") or hdrs.get("location") or ""
        if "/reports/" in loc:
            report_id = loc.rstrip("/").split("/")[-1]
    if not report_id:
        raise AxError("report was accepted (http %s) but no report_id was returned" % code)

    deadline = time.time() + float(args.get("timeout") or 600)
    info = {}
    while time.time() < deadline:
        _, info = ax_api("/api/v1/reports/%s" % report_id)
        status = (info.get("status") or "").lower()
        if status in ("completed", "failed", "error"):
            break
        time.sleep(5)
    status = (info.get("status") or "unknown").lower()
    if status != "completed":
        raise AxError("report %s ended with status %s" % (report_id, status))

    urls = info.get("download") or []
    if isinstance(urls, str):
        urls = [urls]
    wanted = None
    for item in urls:
        if item.lower().endswith("." + fmt) or (".%s?" % fmt) in item.lower():
            wanted = item
    if not wanted:
        raise AxError("report completed but no %s artefact was offered: %s"
                      % (fmt, json.dumps(urls)[:300]))
    path = os.path.join(outdir, "report-%s.%s" % (slug(scan_id), fmt))
    code, blob = ax_api(wanted, raw=True, timeout=180)
    with open(path, "wb") as fh:
        fh.write(blob)
    return {"text": "report saved: %s (%d bytes)\\ntemplate: %s\\nreport_id: %s"
                    % (path, len(blob), template, report_id)}


'''


def swap(text, start_marker, end_marker, replacement):
    start = text.find(start_marker)
    if start < 0:
        raise SystemExit("start marker not found: %r" % start_marker)
    end = text.find(end_marker, start)
    if end < 0:
        raise SystemExit("end marker not found: %r" % end_marker)
    return text[:start] + replacement + text[end + 1:]


def main():
    src = open(PATH, encoding="utf-8").read()
    if "COOKIE_JAR = http.cookiejar.CookieJar()" in src:
        print("already patched")
        return 1

    os.makedirs(BACKUP_DIR, exist_ok=True)
    bak = os.path.join(BACKUP_DIR, "server.py.%d.bak" % int(time.time()))
    shutil.copy2(PATH, bak)
    print("backup:", bak)

    out = src.replace("import json\nimport os\n", NEW_IMPORTS + "import json\nimport os\n", 1)
    out = swap(out, "def ax_api(", "\ndef ax_login(", NEW_CLIENT)
    out = swap(out, "def ax_login(", "\nSEVERITY =", NEW_LOGIN)
    out = swap(out, "def tool_scan_start(", "\ndef tool_scan_status(", NEW_SCAN_START)
    out = swap(out, "def tool_report(", "\ndef tool_import(", NEW_REPORT)

    compile(out, PATH, "exec")
    with open(PATH, "w", encoding="utf-8") as fh:
        fh.write(out)
    print("patched %s (%d -> %d bytes)" % (PATH, len(src), len(out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
