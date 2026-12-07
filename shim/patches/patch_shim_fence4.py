#!/usr/bin/env python3
"""Restrict the fence->tool_call bridge to genuine shell content.

Observed on v10: the model answered with a markdown table inside a fenced block,
and the bridge executed the table text as a bash command. Harmless here, but it
pollutes the session and could run unintended text. New rule: convert only if
  - the fence carries an explicit shell language (bash/sh/shell/zsh/console), or
  - the first non-comment line starts with a known command or an absolute path.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

OLD = '''OPEN_RE = re.compile(r"```(?:bash|sh|shell|zsh|console)?[ \\t]*\\r?\\n")'''
NEW = '''OPEN_RE = re.compile(r"```(?P<lang>bash|sh|shell|zsh|console)?[ \\t]*\\r?\\n")
SHELL_CMDS = (
    "curl", "wget", "python3", "python", "bash", "sh ", "nmap", "nikto", "sqlmap",
    "gobuster", "ffuf", "whatweb", "nuclei", "dig", "nslookup", "openssl", "jq",
    "grep", "sed", "awk", "cat ", "ls ", "find ", "for ", "if ", "echo ", "printf ",
    "docker", "systemctl", "ollama", "git ", "pip3", "npm", "node ", "go ", "make",
)
'''

OLD2 = '''    if not cmd:
        return None
    low = cmd.lower()
    if low.startswith(("отчёт", "отчет", "финальный", "итог", "миссия:")):
        return None
    return cmd
'''
NEW2 = '''    if not cmd:
        return None
    low = cmd.lower()
    if low.startswith(("отчёт", "отчет", "финальный", "итог", "миссия:")):
        return None

    lang = (m.groupdict().get("lang") or "").lower()
    shell_lang = lang in ("bash", "sh", "shell", "zsh", "console")
    first = cmd.lstrip().split("\\n", 1)[0].strip()
    looks_cmd = first.startswith("/") or first.startswith("./") or \\
        low.startswith(SHELL_CMDS) or ("|" in first and low.split(" ")[0] in SHELL_CMDS)
    if not (shell_lang or looks_cmd):
        return None
    # markdown table / prose guard
    if first.startswith("|") or first.startswith("#") or first.startswith("**"):
        return None
    return cmd
'''

src = open(P, encoding="utf-8").read()

if "SHELL_CMDS" in src:
    print("already patched")
    raise SystemExit(0)
if OLD not in src or OLD2 not in src:
    raise SystemExit("anchor missing")

src = src.replace(OLD, NEW, 1).replace(OLD2, NEW2, 1)
shutil.copy2(P, f"{P}.bak-fence4-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched ok")
