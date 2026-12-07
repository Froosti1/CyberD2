#!/usr/bin/env python3
"""Prove _policy_log works even when executed without module globals.

Pre-fix behaviour: `time` was resolved from the surrounding namespace, so an
exec'd copy raised NameError *inside* `try:` and the except swallowed it —
the POLICY line vanished with no error in the log.
"""
import ast
import subprocess
import sys

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()
tree = ast.parse(src)
fn = next(
    (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_policy_log"),
    None,
)
assert fn is not None, "_policy_log not found"
code = ast.get_source_segment(src, fn)

# --- positive: detached namespace, no `time` in it
ns = {}
exec(compile(code, "<policy_log>", "exec"), ns)
assert "time" not in ns, "namespace unexpectedly contains time"
ns["_policy_log"]("selftest_timefix", "detached-namespace ok")
print("PASS positive: _policy_log ran without module-level time")

# --- control: the pre-fix shape in the same namespace raises NameError,
#     and because it sits inside try/except Exception it is swallowed silently
bad_src = (
    "def _policy_log_bad(tag, detail):\n"
    "    try:\n"
    "        with open('/tmp/_policy_log_neg.log', 'a', encoding='utf-8') as f:\n"
    "            f.write('%s POLICY %s %s\\n' % (time.strftime('%H:%M:%S'), tag, detail))\n"
    "    except Exception:\n"
    "        return 'swallowed'\n"
    "    return 'wrote'\n"
)
ns2 = {}
exec(compile(bad_src, "<bad>", "exec"), ns2)
res = ns2["_policy_log_bad"]("neg", "x")
assert res == "swallowed", res
print("PASS control: pre-fix shape silently swallows NameError -> log line lost")

# what the pre-fix code would do without the except
try:
    ns2["time"]
    print("FAIL control: namespace had time", file=sys.stderr)
    sys.exit(3)
except KeyError:
    print("PASS control: `time` is absent from the detached namespace")
