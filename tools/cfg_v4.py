#!/usr/bin/env python3
"""Add glm-4.7-flash-ft:v4 to the CyberStrike provider, drop the dead
glm-4.5-air:q4km-73k entry and make v4 the default model. Idempotent."""
import json
import re
import shutil
import sys
import time

P = "/root/.config/cyberstrike/cyberstrike.jsonc"
AIR = '''        "glm-4.5-air:q4km-73k": {
          "name": "GLM-4.5-Air Q4_K_M 73k ctx",
          "limit": {
            "context": 73728,
            "output": 8192
          }
        },
'''
V3 = '''        "glm-4.7-flash-ft:v3": {
          "name": "GLM-4.7-Flash FT v3 (113 примеров, кодирование)",
          "limit": {
            "context": 73728,
            "output": 8192
          }
        }
'''
V3V4 = '''        "glm-4.7-flash-ft:v3": {
          "name": "GLM-4.7-Flash FT v3 (113 примеров, кодирование)",
          "limit": {
            "context": 73728,
            "output": 8192
          }
        },
        "glm-4.7-flash-ft:v4": {
          "name": "GLM-4.7-Flash FT v4 (123 примера, поведение и отчёт)",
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

if AIR in s:
    s = s.replace(AIR, "", 1)
if V3 in s:
    s = s.replace(V3, V3V4, 1)
s = s.replace('"model": "ollama-local/glm-4.5-air:q4km-73k"',
              '"model": "ollama-local/glm-4.7-flash-ft:v4"', 1)
s = s.replace('"model": "ollama-local/glm-4.7-flash-ft:v3"',
              '"model": "ollama-local/glm-4.7-flash-ft:v4"', 1)

if s == orig:
    print("no changes")
    sys.exit(0)

validate(s)
backup = f"{P}.bak-v4-{time.strftime('%Y%m%d-%H%M%S')}"
shutil.copy2(P, backup)
with open(P, "w", encoding="utf-8") as f:
    f.write(s)
print("backup:", backup)
print("has v4:", "ft:v4" in s, "has air:", "glm-4.5-air" in s)
