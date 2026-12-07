#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keep the panel's model dropdown in sync with one whitelist file.

Why this exists
---------------
The panel stores an explicit model map under the `ollama-local` provider. A
newly built tag is invisible to the panel until that map is edited and the
service restarted - which is exactly how a whole acceptance run was lost
earlier ("session.error" before any request reached the model). Editing the
map by hand is error prone, so the map is generated from a whitelist instead:

    /root/.config/cyberstrike/models.whitelist      (tag | display name)

Only tags listed there survive; everything else is removed from the dropdown
while the weights stay on disk and can be returned by adding a line back.

Safety
------
  * --dry-run prints the new block and writes nothing;
  * --file points at a copy, so the real config can be tested first;
  * the edited file is parsed as JSONC before it is accepted (comments and
    trailing commas removed for the check only);
  * a timestamped backup is kept next to the original.
"""
import argparse
import datetime
import json
import re
import shutil
import subprocess
import sys

CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"
WHITELIST = "/root/.config/cyberstrike/models.whitelist"
PROVIDER = '"ollama-local"'


def loose_json(text):
    text = re.sub(r"^\s*//.*$", "", text, flags=re.M)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    return json.loads(text)


def find_block(text, provider):
    """Span of the `models` object of one provider, by brace matching."""
    p = text.find(provider)
    if p < 0:
        raise SystemExit("провайдер %s не найден" % provider)
    m = text.find('"models"', p)
    if m < 0:
        raise SystemExit("у провайдера нет блока models")
    start = text.find("{", m)
    if start < 0:
        raise SystemExit("блок models не открывается")
    depth, i, in_str, esc = 0, start, False, False
    while i < len(text):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return start, i + 1
        i += 1
    raise SystemExit("не найден конец блока models")


def load_whitelist(path):
    entries = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            tag = parts[0]
            name = parts[1] if len(parts) > 1 and parts[1] else tag
            context = int(parts[2]) if len(parts) > 2 and parts[2] else 73728
            output = int(parts[3]) if len(parts) > 3 and parts[3] else 8192
            entries.append((tag, name, context, output))
    if not entries:
        raise SystemExit("список моделей пуст")
    return entries


def render(entries, indent="      "):
    chunks = []
    for tag, name, context, output in entries:
        chunks.append(
            '%s"%s": {\n'
            '%s  "name": %s,\n'
            '%s  "limit": {\n'
            '%s    "context": %d,\n'
            '%s    "output": %d\n'
            '%s  }\n'
            '%s}' % (indent, tag, indent, json.dumps(name, ensure_ascii=False),
                     indent, indent, context, indent, output, indent, indent))
    return "{\n" + ",\n".join(chunks) + "\n" + indent[:-2] + "}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=CFG)
    ap.add_argument("--whitelist", default=WHITELIST)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--restart", action="store_true")
    args = ap.parse_args()

    entries = load_whitelist(args.whitelist)
    text = open(args.file, encoding="utf-8").read()
    start, end = find_block(text, PROVIDER)
    new_block = render(entries)
    updated = text[:start] + new_block + text[end:]

    loose_json(updated)          # fail before writing, not after
    if args.dry_run:
        print(new_block)
        print("DRY RUN OK: файл разбирается, запись не выполнена")
        return 0

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(args.file, args.file + ".bak-sync-" + stamp)
    with open(args.file, "w", encoding="utf-8") as f:
        f.write(updated)
    loose_json(open(args.file, encoding="utf-8").read())
    print("записано, резервная копия .bak-sync-%s" % stamp)
    print("моделей в списке: %d" % len(entries))
    for tag, name, _c, _o in entries:
        print("  %-32s %s" % (tag, name))

    if args.restart:
        subprocess.run(["systemctl", "restart", "cyberstrike"], check=False)
        subprocess.run(["sleep", "12"], check=False)
        state = subprocess.run(["systemctl", "is-active", "cyberstrike"],
                               capture_output=True, text=True).stdout.strip()
        print("cyberstrike: %s" % state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
