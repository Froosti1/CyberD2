#!/usr/bin/env python3
"""Make the Acunetix token shared across processes: file cache, working login policy, 401 retry."""
import shutil
import time

PATH = "/opt/axmcp/server.py"
TOKEN_FILE = "/root/.ax.token"

HELPERS = '''

TOKEN_FILE = "%s"


def _read_token():
    try:
        with open(TOKEN_FILE, encoding="utf-8") as fh:
            return fh.read().strip()
    except Exception:
        return ""


def _write_token(token):
    try:
        with open(TOKEN_FILE, "w", encoding="utf-8") as fh:
            fh.write(token)
        os.chmod(TOKEN_FILE, 0o600)
    except Exception as exc:
        log("token write failed: %%r" %% (exc,))


def _drop_token():
    try:
        os.unlink(TOKEN_FILE)
    except Exception:
        pass

''' % TOKEN_FILE


def main():
    src = open(PATH, encoding="utf-8").read()
    assert "def ax_conf():" in src

    # 1. Helpers right before ax_conf (after load_env).
    if "_read_token" not in src:
        src = src.replace("\ndef ax_conf():", HELPERS + "\ndef ax_conf():", 1)

    # 2. Token resolution includes the shared file.
    src = src.replace('"token": env.get("AX_TOKEN") or "",',
                      '"token": env.get("AX_TOKEN") or _read_token(),', 1)

    # 3. This Acunetix build rejects logout_previous=false.
    src = src.replace('"logout_previous": False', '"logout_previous": True', 1)

    # 4. Persist the token after login.
    if "_write_token(token)" not in src:
        src = src.replace('    TOKEN_CACHE[(conf["url"], conf["user"])] = token\n',
                          '    TOKEN_CACHE[(conf["url"], conf["user"])] = token\n'
                          '    _write_token(token)\n', 1)

    # 5. On 401 clear both caches before the retry.
    src = src.replace('                TOKEN_CACHE.pop(cache_key, None)\n'
                      '                conf["token"] = ""\n',
                      '                TOKEN_CACHE.pop(cache_key, None)\n'
                      '                _drop_token()\n'
                      '                conf["token"] = ""\n', 1)

    backup = "%s.%d.bak" % (PATH, int(time.time()))
    shutil.copy2(PATH, backup)
    with open(PATH, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("backup:", backup)
    print("helpers:", "_read_token" in src, "| retry:", "_drop_token()" in src,
          "| policy_true:", '"logout_previous": True' in src)


if __name__ == "__main__":
    main()
