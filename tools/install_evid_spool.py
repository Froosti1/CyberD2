#!/usr/bin/env python3
"""Ставит демон спула и правит run_one.sh на /tmp-файлы сессии."""
import os
import py_compile
import shutil
import stat
import sys

DAEMON_SRC = "/root/evid_spool_daemon.py"
DAEMON_DST = "/root/evid_spool_daemon.py"
UNIT = "/etc/systemd/system/evid-spool.service"

UNIT_TEXT = """[Unit]
Description=CyberStrike evidence spool importer
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /root/evid_spool_daemon.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
"""


def patch_run_one():
    p = "/root/run_one.sh"
    s = open(p, encoding="utf-8").read()
    changed = False
    a = '  echo "$SID" >/root/evid_session'
    b = ('  echo "$SID" >/root/evid_session\n'
         '  echo "$SID" >/tmp/cs_evid_session\n'
         '  cp -f /root/scope_allow.txt /tmp/cs_evid_scope 2>/dev/null || true')
    if "/tmp/cs_evid_session" not in s:
        if s.count(a) != 1:
            print("RUNONE_ANCHOR", s.count(a))
            sys.exit(2)
        s = s.replace(a, b, 1)
        changed = True
    c = "rm -f /root/evid_session"
    if c in s and "/tmp/cs_evid_session" in b:
        s = s.replace(c, "rm -f /root/evid_session /tmp/cs_evid_session /tmp/cs_evid_scope", 1)
        changed = True
    if changed:
        open(p, "w", encoding="utf-8").write(s)
        print("RUNONE_PATCHED")
    else:
        print("RUNONE_OK")


def main():
    py_compile.compile(DAEMON_SRC, doraise=True)
    open(UNIT, "w", encoding="utf-8").write(UNIT_TEXT)
    os.chmod(UNIT, 0o644)
    print("UNIT_WRITTEN")
    patch_run_one()


if __name__ == "__main__":
    main()
