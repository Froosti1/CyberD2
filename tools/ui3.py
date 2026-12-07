#!/usr/bin/env python3
"""Extract the exact minified code at the crash offsets from the panel bundle."""
import sys

PATH = "/usr/lib/node_modules/@cyberstrike-io/cyberstrike/web/assets/index-x50gLlH2.js"
# line:col pairs from the user's stack trace (1-based line, 1-based column)
SITES = [
    ("C (throw site)", 1518, 23098),
    ("mi (caller)", 1518, 27563),
    ("Ui (caller)", 1518, 27710),
    ("ns[as hasReview]", 1518, 27729),
]

lines = open(PATH, encoding="utf-8", errors="replace").read().split("\n")
print("total lines: %d" % len(lines))
for label, ln, col in SITES:
    if ln - 1 >= len(lines):
        print("\n=== %s: line %d beyond EOF ===" % (label, ln))
        continue
    s = lines[ln - 1]
    i = col - 1
    print("\n=== %s  (line %d, col %d, line length %d) ===" % (label, ln, col, len(s)))
    print("...%s..." % s[max(0, i - 420):i + 220])
