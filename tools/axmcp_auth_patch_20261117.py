#!/usr/bin/env python3
"""Patch /opt/axmcp/server.py: cache the Acunetix login token and retry once on 401."""
import os
import shutil
import time

PATH = "/opt/axmcp/server.py"

NEW_API = '''def ax_api(path, method="GET", body=None, timeout=60, raw=False, conf=None,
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
    cache_key = (conf["url"], conf["user"])
    opener = _opener(conf)
    last_error = None
    for attempt in (0, 1):
        auth = conf["token"] or conf["key"] or TOKEN_CACHE.get(cache_key)
        if not auth and conf["user"] and conf["pass"]:
            auth = ax_login(conf)
        headers["X-Auth"] = auth
        req = urllib.request.Request(url, data=data, headers=dict(headers), method=method)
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
            if exc.code == 401 and attempt == 0 and conf["user"] and conf["pass"]:
                TOKEN_CACHE.pop(cache_key, None)
                conf["token"] = ""
                last_error = AxError("HTTP 401 on %s %s: %s" % (method, path, detail))
                continue
            raise AxError("HTTP %s on %s %s: %s" % (exc.code, method, path, detail))
        except urllib.error.URLError as exc:
            raise AxError("cannot reach Acunetix at %s: %s" % (conf["url"], exc.reason))
    raise last_error or AxError("authentication failed")


'''


def main():
    src = open(PATH, encoding="utf-8").read()
    start = src.index("def ax_api(")
    end = src.index("def ax_login(conf):")
    patched = src[:start] + NEW_API + src[end:]

    marker = "COOKIE_JAR = http.cookiejar.CookieJar()"
    if "TOKEN_CACHE" not in patched:
        patched = patched.replace(marker, marker + "\nTOKEN_CACHE = {}", 1)
    if '"logout_previous": True' in patched:
        patched = patched.replace('"logout_previous": True', '"logout_previous": False', 1)
    if 'TOKEN_CACHE[(conf["url"], conf["user"])] = token' not in patched:
        patched = patched.replace('    conf["token"] = token\n',
                                  '    conf["token"] = token\n'
                                  '    TOKEN_CACHE[(conf["url"], conf["user"])] = token\n', 1)

    backup = "%s.%d.bak" % (PATH, int(time.time()))
    shutil.copy2(PATH, backup)
    tmp = PATH + ".new"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(patched)
    os.replace(tmp, PATH)
    print("backup:", backup)
    print("size:", len(patched))


if __name__ == "__main__":
    main()
