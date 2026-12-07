#!/usr/bin/env python3
"""Push a local file to the server over the panel shell API and optionally run it."""
import base64
import sys
import time

import psh2


def main():
    local = sys.argv[1]
    remote = sys.argv[2]
    run_it = len(sys.argv) > 3 and sys.argv[3] == "run"
    blob = base64.b64encode(open(local, "rb").read()).decode()
    cmd = "echo %s | base64 -d > %s && wc -c %s" % (blob, remote, remote)
    last = ""
    for attempt in range(4):
        try:
            out = psh2.run(cmd, timeout=120)
            print("PUSH:", out.strip()[:200])
            if run_it:
                print("RUN:", psh2.run("python3 %s" % remote, timeout=240))
            return
        except Exception as exc:  # shell API occasionally returns 500 while busy
            last = str(exc)[:200]
            print("attempt %d failed: %s" % (attempt + 1, last))
            time.sleep(8)
    raise SystemExit("push failed: " + last)


if __name__ == "__main__":
    main()
