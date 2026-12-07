#!/usr/bin/env python3
"""Verify token caching plus automatic re-login after a 401."""
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

code, data = ax.ax_api("/api/v1/me")
print("CALL1 http=%s cached_tokens=%d user=%s" % (
    code, len(ax.TOKEN_CACHE), (data or {}).get("email") or (data or {}).get("username") or "?"))

code, data = ax.ax_api("/api/v1/me")
print("CALL2 http=%s cached_tokens=%d (no second login expected)" % (code, len(ax.TOKEN_CACHE)))

conf = ax.ax_conf()
conf["token"] = "invalid-token-for-test"
code, data = ax.ax_api("/api/v1/me", conf=conf)
print("CALL3_AFTER_401 http=%s -> re-login recovered=%s" % (code, code == 200))
