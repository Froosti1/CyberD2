#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Show answers behind each benchmark row for selected models."""
import json
import sys

OUT = "/root/evidence"


def main():
    keys = sys.argv[1:] or ["glm-4.7-flash_latest"]
    data = {}
    for k in keys:
        try:
            data[k] = json.load(open("%s/brain_%s.json" % (OUT, k), encoding="utf-8"))
        except FileNotFoundError:
            print("no file for", k)
    for k, d in data.items():
        print("\n######## %s  %d/%d  avg %.1fs  xml=%s  http_err=%s" % (
            k, d.get("passed"), d.get("total"), d.get("seconds_avg") or 0,
            d.get("text_xml_calls"), d.get("http_errors")))
        for r in d["rows"]:
            mark = "PASS" if r["pass"] else "FAIL"
            print("\n %-3s %s %s" % (r["id"], r["cat"], mark))
            if not r["pass"]:
                print("   почему: %s" % "; ".join(r["failed"])[:200])
            if r.get("tools"):
                print("   вызовы: %s" % ", ".join(r["tools"]))
            if r.get("call_args"):
                print("   аргум.: %s" % " | ".join(r["call_args"])[:220])
            if r.get("snippet"):
                print("   ответ: %s" % r["snippet"][:300])


if __name__ == "__main__":
    main()
