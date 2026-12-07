#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Убивает зависшие прогоны миссий по /proc, не задевая собственный shell.

pkill -f по этим шаблонам убивает сам ssh-процесс: строка шаблона есть в его
командной строке. Здесь фильтр читает /proc/<pid>/cmdline и пропускает себя,
родителя и любые процессы, чей cmdline содержит 'cs_kill_missions'.
"""
import os
import signal

SELF = os.getpid()
SKIP = {SELF, os.getppid()}
PAT = (b"mission_run.sh", b"run_one.sh", b"new_session.py")
killed = []
for pid in os.listdir("/proc"):
    if not pid.isdigit() or int(pid) in SKIP:
        continue
    try:
        cmd = open("/proc/%s/cmdline" % pid, "rb").read().replace(b"\0", b" ")
    except OSError:
        continue
    if b"cs_kill_missions" in cmd or b"cs_probe" in cmd:
        continue
    if any(p in cmd for p in PAT):
        try:
            os.kill(int(pid), signal.SIGKILL)
            killed.append((int(pid), cmd.decode("utf-8", "replace")[:90]))
        except OSError:
            pass
for pid, cmd in killed:
    print("killed", pid, cmd)
print("total killed:", len(killed))
