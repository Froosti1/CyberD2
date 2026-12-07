#!/usr/bin/env python3
"""Inject a tool-call format contract into every request that carries tools.

Rationale: the fine-tuned GLM emits fenced ```bash blocks (and stray
</arg_value></tool_call> fragments) when the prompt is a long multi-step mission,
even though it emits correct native tool_calls for short prompts. A system-level
contract restores the format without retraining.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

CONTRACT_FN = '''
CONTRACT = (
    "\\n\\nФОРМАТ ОТВЕТА (обязательно): вызывай инструменты ТОЛЬКО нативным tool_call "
    "с JSON-аргументами. Запрещено писать команды в блоках ```, обычным текстом или "
    "разметкой <tool_call> — такие команды не выполняются. Нужен инструмент — сразу "
    "tool_call без пояснений. Обычный текст — только итоговый отчёт."
)
CONTRACT_MARK = "ФОРМАТ ОТВЕТА (обязательно)"


def inject_contract(data):
    """Append the format contract to the system message (idempotent)."""
    if not data.get("tools"):
        return
    msgs = data.get("messages")
    if not isinstance(msgs, list):
        return
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":
            c = m.get("content")
            if isinstance(c, str) and CONTRACT_MARK not in c:
                m["content"] = c + CONTRACT
            return
    msgs.insert(0, {"role": "system", "content": CONTRACT.strip()})


'''

with open(P, encoding="utf-8") as f:
    src = f.read()

if "CONTRACT_MARK" in src:
    print("already patched")
    raise SystemExit(0)

if "def prune_tools(data):" not in src:
    raise SystemExit("anchor 1 missing")

src = src.replace("def prune_tools(data):", CONTRACT_FN.lstrip("\n") + "def prune_tools(data):", 1)

anchor2 = "                    tb, ta, tnames = prune_tools(data)\n"
if anchor2 not in src:
    raise SystemExit("anchor 2 missing")
src = src.replace(anchor2, anchor2 + "                    inject_contract(data)\n", 1)

shutil.copy2(P, f"{P}.bak-{time.strftime('%H%M%S')}")
with open(P, "w", encoding="utf-8") as f:
    f.write(src)

import py_compile  # noqa: E402

py_compile.compile(P, doraise=True)
print("patched ok")
