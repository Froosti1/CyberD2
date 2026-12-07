#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""O3: чистка списка моделей в панели CyberStrike + добавление дообученной модели.

- удаляет llama-local (llama-glm53 disabled -> 503 при выборе)
- удаляет ollama-local/glm-4.5-air:q4km (веса удалены в P3)
- добавляет ollama-local/glm-4.7-flash-ft:latest
Комментарии JSONC при перезаписи теряются — исходник сохраняется в бэкап.
"""
import json, os, re, shutil, sys, time

CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"
FT_V2 = "glm-4.7-flash-ft:v2"
FT_V1 = "glm-4.7-flash-ft:latest"
FT_V3 = "glm-4.7-flash-ft:v3"


def strip_jsonc(s):
    out, i, n = [], 0, len(s)
    in_str = False
    esc = False
    while i < n:
        c = s[i]
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and s[i + 1] == "/":
            while i < n and s[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and s[i + 1] == "*":
            i += 2
            while i + 1 < n and not (s[i] == "*" and s[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def main():
    raw = open(CFG, encoding="utf-8").read()
    data = json.loads(strip_jsonc(raw))
    prov = data.get("provider", {})

    removed = []
    if "llama-local" in prov:
        prov.pop("llama-local")
        removed.append("provider llama-local")

    ol = prov.get("ollama-local", {})
    models = ol.get("models", {})
    for gone in ("glm-4.5-air:q4km",):
        if gone in models:
            models.pop(gone)
            removed.append("model " + gone)

    models[FT_V2] = {"name": "GLM-4.7-Flash FT v2 (наш корпус, 99 примеров)",
                     "limit": {"context": 73728, "output": 8192}}
    models[FT_V3] = {"name": "GLM-4.7-Flash FT v3 (113 примеров, кодирование)",
                     "limit": {"context": 73728, "output": 8192}}
    models[FT_V1] = {"name": "GLM-4.7-Flash FT v1 (первый прогон)",
                     "limit": {"context": 73728, "output": 8192}}

    bak = CFG + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(CFG, bak)
    with open(CFG, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("backup:", bak)
    print("removed:", removed)
    print("models:", json.dumps({k: v.get("name") for k, v in models.items()}, ensure_ascii=False))
    print("providers:", list(prov))


if __name__ == "__main__":
    main()
