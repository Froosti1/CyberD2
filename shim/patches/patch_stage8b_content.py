#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч 8b: _is_mission и inject_contract понимают content как массив частей.

Проверка 03.12: после патча 8a поправка [[NOSTART]] не срабатывала на миссиях
панели (в логе нет nostart_hint, кроме ручного запроса). Панель присылает
content в формате OpenAI-совместимых частей (список dict), а _is_mission
проверял только строку — поэтому миссия не распознавалась, и в system
не добавлялись ни контракт, ни AGENTS.md, ни NOSTART.

Патч вводит _text_of() (строки и массивы частей) и _add_system_text(),
который дописывает текст в строку или в первую текстовую часть массива.
"""
import hashlib
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"

HELPERS = '''

def _text_of(content):
    """Текст из строки или из массива частей OpenAI (list of dict)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if isinstance(p, dict):
                t = p.get("text")
                if not isinstance(t, str):
                    t = p.get("content")
                if isinstance(t, str):
                    parts.append(t)
            elif isinstance(p, str):
                parts.append(p)
        return " ".join(parts)
    return ""


def _add_system_text(m, text):
    """Дописать текст в system-сообщение любого формата."""
    c = m.get("content")
    if isinstance(c, list):
        for p in c:
            if isinstance(p, dict) and isinstance(p.get("text"), str):
                p["text"] += text
                return
        c.append({"type": "text", "text": text})
        return
    m["content"] = (c if isinstance(c, str) else str(c or "")) + text

'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if "_text_of" in src:
        print("уже пропатчен")
        return 0

    # 1. helpers перед _is_mission
    anchor = "def _is_mission(msgs):"
    if anchor not in src:
        print("НЕТ anchor _is_mission")
        return 1
    src = src.replace(anchor, HELPERS.strip("\n") + "\n\n\n" + anchor, 1)

    # 2. _is_mission через _text_of
    old_is = '''    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "user":
            c = m.get("content")
            if isinstance(c, str):
                t = c.strip()
                if t.startswith("Миссия") or "127.0.0.1:8080" in t or "testaspnet.vulnweb.com" in t:
                    return True
    return False'''
    new_is = '''    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "user":
            t = _text_of(m.get("content")).strip()
            if t and (t.startswith("Миссия") or "127.0.0.1:8080" in t
                      or "testaspnet.vulnweb.com" in t):
                return True
    return False'''
    if old_is not in src:
        print("НЕТ блока _is_mission")
        return 1
    src = src.replace(old_is, new_is, 1)

    # 3. вставка в system-сообщение через _add_system_text
    old_loop = '''    nostart = NOSTART if _no_tool_results(msgs) else ""
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":
            c = m.get("content")
            if not isinstance(c, str):
                c = str(c or "")
            if CONTRACT_MARK not in c:
                c += CONTRACT
            if extra and extra_mark not in c:
                c += extra_header + extra
            if nostart and NOSTART_MARK not in c:
                c += "\\n\\n" + nostart
            m["content"] = c
            if nostart:
                _policy_log("nostart_hint", "no tool results in context")
            return'''
    new_loop = '''    nostart = NOSTART if _no_tool_results(msgs) else ""
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":
            c = _text_of(m.get("content"))
            add = ""
            if CONTRACT_MARK not in c:
                add += CONTRACT
            if extra and extra_mark not in c:
                add += extra_header + extra
            if nostart and NOSTART_MARK not in c:
                add += "\\n\\n" + nostart
            if add:
                _add_system_text(m, add)
            if nostart:
                _policy_log("nostart_hint", "mode=%s" % type(m.get("content")).__name__)
            return'''
    if old_loop not in src:
        print("НЕТ блока system-вставки")
        return 1
    src = src.replace(old_loop, new_loop, 1)

    bak = SRC + ".bak-content-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
