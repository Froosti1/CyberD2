#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Регистрирует v23 в конфиге панели и делает её моделью по умолчанию.

Панель отвечает ProviderModelNotFoundError, если тега нет в списке models
провайдера ollama-local, поэтому одной смены поля "model" недостаточно.
Печатает прежнюю модель, чтобы откат был однострочным.
"""
import re
import shutil
import sys
import time

P = "/root/.config/cyberstrike/cyberstrike.jsonc"
TAG = "glm-4.7-flash-ft:v23"
ENTRY = """        "glm-4.7-flash-ft:v23": {
          "name": "GLM-4.7-Flash FT v23 (SFT r9 + скелеты ответов)",
          "limit": {
            "context": 73728,
            "output": 8192
          }
        },
"""


def main():
    text = open(P, encoding="utf-8").read()
    old = re.search(r'"model":\s*"([^"]+)"', text)
    print("old model:", old.group(1) if old else "?")

    if '"glm-4.7-flash-ft:v23": {' not in text:
        anchor = '        "glm-4.7-flash-ft:v16": {'
        if anchor not in text:
            print("models anchor not found")
            return 2
        text = text.replace(anchor, ENTRY + anchor, 1)

    text = re.sub(r'("model":\s*)"[^"]+"', r'\1"ollama-local/%s"' % TAG, text, count=1)
    open(P, "w", encoding="utf-8").write(text)
    print("new model:", re.search(r'"model":\s*"([^"]+)"', text).group(1))
    print("v23 entries:", text.count('"glm-4.7-flash-ft:v23"'))
    return 0


if __name__ == "__main__":
    bak = "%s.bak-v23-%s" % (P, time.strftime("%H%M%S"))
    shutil.copy2(P, bak)
    print("backup:", bak)
    sys.exit(main())
