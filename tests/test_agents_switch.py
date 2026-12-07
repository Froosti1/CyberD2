#!/usr/bin/env python3
"""Проверка: маркер [[GENERIC-SCAN]] включает generic-профиль, без маркера — обычный."""
import importlib.util
import sys

SPEC = importlib.util.spec_from_file_location("llm_shim", "/opt/llm-shim/llm_shim.py")
mod = importlib.util.module_from_spec(SPEC)
sys.modules["llm_shim"] = mod
SPEC.loader.exec_module(mod)

cases = [
    ("по маркеру", [{"role": "user", "content": "просканируй https://bshm.company [[GENERIC-SCAN]]"}], "[[AGENTS-GENERIC]]"),
    ("без маркера", [{"role": "user", "content": "обычная лабораторная миссия"}], "[[AGENTS-GENERIC]]"),
    ("без msgs", None, "[[AGENTS-GENERIC]]"),
]

ok = True
for label, msgs, marker in cases:
    text, mark = mod._agents_md(msgs) if msgs is not None else mod._agents_md()
    has = marker in text
    expected = label == "по маркеру"
    good = has == expected
    ok = ok and good
    print(f"{label:14} len={len(text):6} marker={has} expected={expected} {'OK' if good else 'FAIL'}")

# обычный профиль должен содержать лабораторные правила, generic — нет
lab, _ = mod._agents_md([{"role": "user", "content": "x"}])
gen, _ = mod._agents_md([{"role": "user", "content": "x [[GENERIC-SCAN]]"}])
print("lab содержит RULE-ENDING:", "RULE-ENDING" in lab)
print("generic содержит RULE-ENDING:", "RULE-ENDING" in gen)
print("generic содержит evid_single:", "evid_single" in gen)
print("lab содержит evid_single:", "evid_single" in lab)
print("RESULT:", "OK" if ok else "FAIL")
sys.exit(0 if ok else 1)
