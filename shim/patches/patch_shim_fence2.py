#!/usr/bin/env python3
"""Make the fence parser tolerant of the truncated shape emitted by the
fine-tune: an opening ```bash with no closing fence, terminated by stray
</arg_value></tool_call> markup or end of message."""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

OLD = '''def extract_command(text):
    """Return a shell command from the first fenced block, or None."""
    if not text or "```" not in text:
        return None
    t = JUNK_RE.sub("", text)
    m = FENCE_RE.search(t)
    if not m:
        return None
    lines = [ln.rstrip() for ln in m.group(1).split("\\n")]
    lines = [ln for ln in lines if ln.strip() and not ln.strip().startswith("#")]
    return "\\n".join(lines).strip() or None
'''

NEW = '''OPEN_RE = re.compile(r"```(?:bash|sh|shell|zsh|console)?[ \\t]*\\r?\\n")
MAX_CMD = 4000


def extract_command(text):
    """Return a shell command from the first fenced block, or None.

    Handles both a closed fence and the truncated shape the fine-tune emits,
    where the closing fence is replaced by </arg_value></tool_call>.
    """
    if not text or "```" not in text:
        return None
    t = JUNK_RE.sub("", text)
    m = OPEN_RE.search(t)
    if not m:
        return None
    body = t[m.end():]
    end = body.find("```")
    if end >= 0:
        body = body[:end]
    if len(body) > MAX_CMD:
        body = body[:MAX_CMD]
    lines = [ln.rstrip() for ln in body.split("\\n")]
    lines = [ln for ln in lines if ln.strip() and not ln.strip().startswith("#")]
    cmd = "\\n".join(lines).strip()
    if not cmd:
        return None
    low = cmd.lower()
    if low.startswith(("отчёт", "отчет", "финальный", "итог", "миссия:")):
        return None
    return cmd
'''

with open(P, encoding="utf-8") as f:
    src = f.read()

if "OPEN_RE" in src:
    print("already patched")
    raise SystemExit(0)

if OLD not in src:
    raise SystemExit("anchor missing")

shutil.copy2(P, f"{P}.bak-fence2-{time.strftime('%H%M%S')}")
src = src.replace(OLD, NEW, 1)
with open(P, "w", encoding="utf-8") as f:
    f.write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched ok")
