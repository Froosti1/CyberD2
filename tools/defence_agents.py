#!/usr/bin/env python3
"""Remove ``` fences from AGENTS.md.

The fine-tuned GLM copies the style of the system prompt: its §9 "quick start
commands" are shown as ```bash blocks, and the model then answers missions with
fenced commands instead of native tool_calls, which the panel never executes.
Blocks are re-emitted as indented text (same content, no fence markers).
"""
import re
import shutil
import time

P = "/root/.config/cyberstrike/AGENTS.md"
RULE = (
    "\n9. **Команды — только аргументом tool_call.** Никогда не оформляй команды "
    "блоками кода и не пиши их обычным текстом: текстовая команда не выполняется. "
    "Нужен shell — вызови инструмент `bash` и передай команду в аргументе.\n"
)

with open(P, encoding="utf-8") as f:
    src = f.read()

shutil.copy2(P, f"{P}.bak-defence-{time.strftime('%Y%m%d-%H%M%S')}")

def repl(m):
    body = m.group(1).strip("\n")
    indented = "\n".join(("    " + line) if line.strip() else "" for line in body.split("\n"))
    return indented

out = re.sub(r"```[^\n]*\n(.*?)```", repl, src, flags=re.S)

if "Никогда не оформляй команды" not in out:
    # append the rule right after rule 8 of section 10
    anchor = "8. **Payload кодируй ровно один раз.**"
    i = out.find(anchor)
    if i >= 0:
        j = out.find("\n\n", i)
        out = out[:j] + "\n" + RULE + out[j:]
    else:
        out += RULE

with open(P, "w", encoding="utf-8") as f:
    f.write(out)

print("fences_before:", src.count("```"), "fences_after:", out.count("```"))
print("rule:", "ok" if "Никогда не оформляй команды" in out else "MISSING")
