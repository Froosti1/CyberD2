#!/usr/bin/env python3
"""Dump scanning profiles and check whether the scanner process is still running."""
import json
import subprocess
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402


def get(path):
    try:
        out = ax.ax_api(path)
        if isinstance(out, tuple):
            out = next((i for i in reversed(out) if isinstance(i, dict)), {})
        return out
    except Exception as exc:
        return {"error": str(exc)[:160]}


profiles = get("/api/v1/scanning_profiles")
rows = profiles.get("scanning_profiles") or profiles.get("profiles") or []
print("COUNT:", len(rows))
for p in rows[:12]:
    print("PROFILE:", p.get("profile_id"), "|", p.get("name"))
print("---WVSC---")
print(subprocess.run(["pgrep", "-a", "wvsc"], capture_output=True, text=True).stdout[:400] or "none")
