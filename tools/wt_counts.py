#!/usr/bin/env python3
"""Group the 98 findings into the sinks I actually inspected, with counts."""
import collections
import json

PATH = "/root/engagements/wondertech.ua/acunetix/findings-c3404c20-2a80-4929-8a86-ea37d14f2ba4.json"
vulns = json.load(open(PATH, encoding="utf-8"))


def category(param):
    if not param:
        return "request URI / path fragment"
    if param.startswith("extra_fields_sl["):
        return "price-filter inputs"
    if param.startswith("/") or param.startswith("("):
        return "request URI / path fragment"
    if param in ("option", "controller", "task", "Itemid", "format", "view", "start"):
        return "Joomla router parameters"
    return "form fields echoed into the page"


groups = collections.defaultdict(list)
for v in vulns:
    groups[category(v.get("affects_detail"))].append(v.get("affects_detail"))

print("total: %d" % len(vulns))
for cat, params in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    uniq = sorted(set(params))
    print("\n%s : %d findings" % (cat, len(params)))
    print("  distinct parameters: %d" % len(uniq))
    for p in uniq[:8]:
        print("    %s" % p)
    if len(uniq) > 8:
        print("    ... and %d more" % (len(uniq) - 8))

sev = collections.Counter(v.get("severity") for v in vulns)
conf = collections.Counter(v.get("confidence") for v in vulns)
print("\nseverity: %s" % dict(sev))
print("confidence: %s" % dict(conf))
print("check types: %s" % dict(collections.Counter(v.get("vt_name") for v in vulns)))
