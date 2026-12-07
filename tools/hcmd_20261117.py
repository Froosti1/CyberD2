#!/usr/bin/env python3
"""Run one shell command on the client host through the panel shell API."""
import sys
import time

import psh2

cmd = sys.argv[1]
for attempt in range(4):
    try:
        print(psh2.run(cmd, timeout=120))
        break
    except Exception as exc:
        print("attempt %d: %s" % (attempt + 1, str(exc)[:200]))
        time.sleep(6)
