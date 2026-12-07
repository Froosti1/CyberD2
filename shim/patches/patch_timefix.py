#!/usr/bin/env python3
"""Fix HOOK_ERR guard:name 'time' is not defined in _policy_log."""
p = "/opt/llm-shim/llm_shim.py"
s = open(p, encoding="utf-8").read()

old = (
    'def _policy_log(tag, detail):\n'
    '    """Append one line per injection; the log had no hint trace before."""\n'
    '    try:\n'
)
new = (
    'def _policy_log(tag, detail):\n'
    '    """Append one line per injection; the log had no hint trace before."""\n'
    '    import time  # hooks run in a detached namespace without module globals\n'
    '    try:\n'
)

n = s.count(old)
print("matches:", n)
assert n == 1, n
s = s.replace(old, new)
open(p, "w", encoding="utf-8").write(s)
print("patched")
