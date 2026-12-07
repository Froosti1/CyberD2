#!/usr/bin/env python3
"""Check whether the panel shell API can spawn bash in the previously failing session context."""
import json
import sys

import psh2

sid = sys.argv[1] if len(sys.argv) > 1 else "ses_e17421f28ffeR1BhNaEXe3dd94"
for attempt in range(3):
    try:
        data = psh2.post("/session/%s/shell" % sid,
                         {"command": "echo spawn_ok; pwd; ls -d /root/patch", "agent": "cyberstrike"},
                         timeout=120)
        out = []
        for part in data.get("parts") or []:
            if not isinstance(part, dict):
                out.append(str(part)[:300])
                continue
            state = part.get("state") or {}
            if not isinstance(state, dict):
                out.append(str(state)[:300])
                continue
            if state.get("status") == "error":
                out.append("ERROR: " + str(state.get("error"))[:300])
            output = state.get("output") or {}
            if not isinstance(output, dict):
                out.append(str(output)[:600])
                continue
            for item in output.get("items", []) or []:
                if item.get("type") == "stdout":
                    out.append(item.get("text", "").rstrip())
        print("sid=%s" % sid)
        print("\n".join(out)[:1200] or json.dumps(data)[:800])
        break
    except Exception as exc:
        print("attempt %d failed: %s" % (attempt + 1, str(exc)[:200]))
