#!/usr/bin/env python3
"""Register v4b/v3b (rebuilt with RENDERER+PARSER) in the panel and make v4b default."""
import json
import re
import shutil
import sys
import time

P = "/root/.config/cyberstrike/cyberstrike.jsonc"

V4 = '''        "glm-4.7-flash-ft:v4": {
          "name": "GLM-4.7-Flash FT v4 (123 примера, поведение и отчёт)",
          "limit": {
            "context": 73728,
            "output": 8192
          }
        }
'''
V4_EXT = '''        "glm-4.7-flash-ft:v4": {
          "name": "GLM-4.7-Flash FT v4 (123 примера, поведение и отчёт)",
          "limit": {
            "context": 73728,
            "output": 8192
          }
        },
        "glm-4.7-flash-ft:v3b": {
          "name": "GLM-4.7-Flash FT v3b (113 примеров, исправленный шаблон)",
          "limit": {
            "context": 73728,
            "output": 8192
          }
        },
        "glm-4.7-flash-ft:v4b": {
          "name": "GLM-4.7-Flash FT v4b (123 примера, исправленный шаблон)",
          "limit": {
            "context": 73728,
            "output": 8192
          }
        }
'''


def validate(text):
    stripped = re.sub(r"^\s*//.*$", "", text, flags=re.M)
    json.loads(stripped)


with open(P, encoding="utf-8") as f:
    s = f.read()
orig = s

if "ft:v4b" not in s:
    if V4 in s:
        s = s.replace(V4, V4_EXT, 1)
    else:
        print("anchor for v4 not found", file=sys.stderr)
        sys.exit(2)

s = s.replace('"model": "ollama-local/glm-4.7-flash-ft:v4"',
              '"model": "ollama-local/glm-4.7-flash-ft:v4b"', 1)

if s == orig:
    print("no changes")
    sys.exit(0)

validate(s)
backup = f"{P}.bak-v4b-{time.strftime('%Y%m%d-%H%M%S')}"
shutil.copy2(P, backup)
with open(P, "w", encoding="utf-8") as f:
    f.write(s)
print("backup:", backup)
print("models:", s.count("glm-4.7-flash-ft:"))
print("default v4b:", '"model": "ollama-local/glm-4.7-flash-ft:v4b"' in s)
