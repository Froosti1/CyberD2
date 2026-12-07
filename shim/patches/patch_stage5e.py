import re
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"
shutil.copy2(P, "/root/backups/shim-stage5e-%s.bak" % time.strftime("%Y%m%d-%H%M%S"))
s = open(P, encoding="utf-8").read()


def cut(start, end):
    global s
    pat = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    s2, n = pat.subn("", s, count=1)
    assert n == 1, "cut failed: %r" % start[:40]
    s = s2


cut('    try:\n        _ms = (data or {}).get("messages") if isinstance(data, dict) else None\n',
    '_policy_log("strip_entry_err", repr(_e)[:90])\n')
cut('                    try:\n                        _u = [str(_x.get("content") or "")[:60]',
    '_policy_log("req_mission_err", repr(_e)[:80])\n')
cut('                    _policy_log("ndjson_seen", "type=%s tc=%s" %',
    'if isinstance(_m, dict) else -1))\n')

# the three hooks were fed the raw upstream line (bytes) instead of the request
for name in ("repair_report_args", "enforce_ingest"):
    old = '%s(_m.get("tool_calls"), line)' % name
    new = '%s(_m.get("tool_calls"), data)' % name
    if s.count(old) == 1:
        s = s.replace(old, new)
old = 'guard_duplicate_report(_m.get("tool_calls"), line, self._tmap)'
new = 'guard_duplicate_report(_m.get("tool_calls"), data, self._tmap)'
if s.count(old) == 1:
    s = s.replace(old, new)

if "DEDUPE_LIMIT = 2" in s:
    s = s.replace("DEDUPE_LIMIT = 2", "DEDUPE_LIMIT = 3")
open(P, "w", encoding="utf-8").write(s)
print("cleaned; dedupe_limit", re.search(r"DEDUPE_LIMIT = (\d+)", s).group(1))
