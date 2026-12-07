#!/usr/bin/env python3
"""Drive the Acunetix installer over a PTY, answering its prompts in order."""

import fcntl
import os
import pty
import re
import select
import struct
import termios
import time

INSTALLER = "/opt/acunetix-src/Acunetix_cracked/acunetix_13.0.200217097_x64_.sh"
WORKDIR = "/opt/acunetix-src/Acunetix_cracked"
LOG = "/root/ax-install.log"
FAKEBIN = "/root/fakebin"
EMAIL = "admin@cyberstrike.local"
PASSWORD = "<REDACTED>"
TIMEOUT = 2700

STEPS = [
    (rb">>> ", b"\n", "enter-to-continue"),
    (rb"Accept the license terms\? \[yes\|no\]", b"yes\n", "eula-accept"),
    (rb"Hostname \[[^\]]*\]:", b"\n", "hostname"),
    (rb"Email: ", (EMAIL + "\n").encode(), "email"),
    (rb"Password: "<REDACTED>"\n").encode(), "password"),
    (rb"Password again: ", (PASSWORD + "\n").encode(), "password-again"),
]


def main():
    env = dict(os.environ)
    env["PATH"] = FAKEBIN + ":" + env.get(
        "PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    )
    env["TERM"] = "dumb"

    log = open(LOG, "wb", buffering=0)
    log.write(b"=== installer starting ===\n")

    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(WORKDIR)
        os.execve("/bin/bash", ["/bin/bash", INSTALLER], env)

    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 200, 0, 0))
    except OSError:
        pass

    buf = b""
    step = 0
    started = time.time()
    while True:
        if time.time() - started > TIMEOUT:
            log.write(b"\n=== TIMEOUT after %ds (step=%d) ===\n" % (TIMEOUT, step))
            break
        try:
            ready, _, _ = select.select([fd], [], [], 2.0)
        except OSError:
            break
        if ready:
            try:
                chunk = os.read(fd, 8192)
            except OSError:
                break
            if not chunk:
                break
            log.write(chunk)
            buf += chunk
            while step < len(STEPS):
                pat, reply, name = STEPS[step]
                m = re.search(pat, buf)
                if not m:
                    break
                time.sleep(0.3)
                os.write(fd, reply)
                log.write(b"\n>>> [driver] %s\n" % name.encode())
                buf = buf[m.end():]
                step += 1
            if len(buf) > 100000:
                buf = buf[-20000:]
        else:
            try:
                wpid, status = os.waitpid(pid, os.WNOHANG)
            except OSError:
                break
            if wpid:
                log.write(b"\n=== installer exited, waitstatus=%d ===\n" % status)
                break

    try:
        os.waitpid(pid, 0)
    except OSError:
        pass
    log.write(b"\n=== driver done, steps answered=%d/%d ===\n" % (step, len(STEPS)))
    log.close()


if __name__ == "__main__":
    main()
