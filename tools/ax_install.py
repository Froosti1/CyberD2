#!/usr/bin/env python3
"""Drive the Acunetix installer through a PTY, answering its prompts.

Prompts (read from install script):
    Accept the license terms? [yes|no]  -> yes
    Hostname [<current>]:               -> <enter>  (accept default)
    Email:                              -> EMAIL
    Password:                           -> PASSWORD
    Password again:                     -> PASSWORD

Everything the installer prints is captured to /root/ax-install.log.
"""
import os
import pty
import re
import select
import sys
import time

INSTALLER = "/opt/acunetix-src/Acunetix_cracked/acunetix_13.0.200217097_x64_.sh"
WORKDIR = "/opt/acunetix-src/Acunetix_cracked"
LOG = "/root/ax-install.log"
EMAIL = "admin@cyberstrike.local"
PASSWORD = "<REDACTED>"
TIMEOUT = 1800

RULES = [
    (re.compile(rb"Accept the license terms\?|\[no\] >>>", re.I), b"yes\n", "eula"),
    (re.compile(rb"Hostname \[[^\]]*\]:", re.I), b"\n", "hostname"),
    (re.compile(rb"Password again:", re.I), (PASSWORD + "\n").encode(), "password2"),
    (re.compile(rb"Password:"<REDACTED>"\n").encode(), "password"),
    (re.compile(rb"Email:", re.I), (EMAIL + "\n").encode(), "email"),
)

answered = set()
log = open(LOG, "wb", buffering=0)


def main():
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(WORKDIR)
        os.environ["TERM"] = "dumb"
        os.execv("/bin/bash", ["/bin/bash", INSTALLER])

    log.write(b"=== installer started pid=%d ===\n" % pid)
    buf = b""
    started = time.time()
    status = None

    while True:
        if time.time() - started > TIMEOUT:
            log.write(b"\n=== TIMEOUT ===\n")
            break
        try:
            r, _w, _x = select.select([fd], [], [], 2.0)
        except OSError:
            break
        if fd in r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            log.write(chunk)
            buf = (buf + chunk)[-4000:]
            for pattern, reply, name in RULES:
                if pattern.search(buf):
                    if name == "eula" and name in answered:
                        continue
                    os.write(fd, reply)
                    if name != "eula":
                        answered.add(name)
                    log.write(b"\n>>> [driver] answered %s\n" % name.encode())
                    if name == "eula":
                        answered.add(name)
                    buf = b""
                    break
        else:
            try:
                done, st = os.waitpid(pid, os.WNOHANG)
                if done:
                    status = st
                    break
            except OSError:
                break

    try:
        os.waitpid(pid, 0)
    except OSError:
        pass
    log.write(b"\n=== installer finished, status=%s ===\n" % str(status).encode())
    log.close()


if __name__ == "__main__":
    main()
