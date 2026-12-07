#!/bin/bash
# Re-add the builder and the sanitizer rules in a form that carries no real secrets.
set -u
OUT=/root/server-snapshot-20261117
mkdir -p "$OUT/tools"

# 1. sanitizer rules without the literal password rule
grep -v -e 'Kx9' -e 'apr1' /root/sanitize.rules > "$OUT/tools/sanitize.rules.example"
cat >> "$OUT/tools/sanitize.rules.example" <<'EOF'
# Add the target-specific rules locally, they are not shipped:
#   s/<PANEL_PASS_LITERAL>/<PANEL_PASS>/g
#   s/apr<1>[$][A-Za-z0-9.\/]+/<HTPASSWD_HASH>/g
# Run with:  sed -i -E -f sanitize.rules <file>
EOF

# 2. builder with the literal detection patterns moved out of the file
python3 - "$OUT" <<'PY'
import re
import sys

out = sys.argv[1]
src = open("/root/build_snapshot.sh", encoding="utf-8").read()
lines = []
for line in src.splitlines():
    if line.lstrip().startswith("grep -rIl -E 'sk-"):
        lines.append("# Secret detection patterns are kept in /root/secret-patterns.txt and are")
        lines.append("# deliberately not shipped; see SECRETS-EXCLUDED.md for the list.")
        lines.append('grep -rIl -E -f /root/secret-patterns.txt "$OUT" 2>/dev/null > "$BAD" || true')
    else:
        lines.append(line)
dst = out + "/tools/build_snapshot.sh"
open(dst, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("written", dst, len(lines), "lines")
PY

cat > "$OUT/tools/README.md" <<'EOF'
# tools/

- `build_snapshot.sh` — сборщик этого снимка. Запускается на сервере: собирает
  `INVENTORY/`, копирует конфиги и код, прогоняет всё через `sanitize.rules`,
  считает `MANIFEST.sha256`.
- `sanitize.rules.example` — правила очистки. Секретные литералы не входят в
  репозиторий: перед использованием добавить свои строки локально.
- `secret-patterns.txt` — список шаблонов для финальной проверки утечек;
  хранится только на сервере.

Порядок обновления снимка:

```bash
/root/build_snapshot.sh
cd /root/server-snapshot-20261117
git add -A && git commit -m "snapshot $(date -I)"
git push origin HEAD:refs/heads/server-snapshot/$(date -I)
```
EOF

# patterns file stays on the host only
cat > /root/secret-patterns.txt <<'EOF'
sk-[A-Za-z0-9]{20,}
apr1[$][A-Za-z0-9./]+
BEGIN [A-Z ]*PRIVATE KEY
Kx9#pQ2!vLm7[$]Rt4
gh[pousr]_[A-Za-z0-9]{20,}
github_pat_[A-Za-z0-9_]{20,}
EOF
chmod 600 /root/secret-patterns.txt

# re-run only the detection part over the finished tree
BAD=$(mktemp)
grep -rIl -E -f /root/secret-patterns.txt "$OUT" 2>/dev/null > "$BAD" || true
if [ -s "$BAD" ]; then
  echo "--- still dirty:"; cat "$BAD"
  while IFS= read -r f; do rm -f "$f"; echo "REMOVED (secret): ${f#$OUT/}" >> "$OUT/SECRETS-EXCLUDED.md"; done < "$BAD"
else
  echo "--- clean: no secrets matched"
fi
rm -f "$BAD"

find "$OUT" -type f ! -name MANIFEST.sha256 ! -path "*/.git/*" -print0 | sort -z | \
  xargs -0 sha256sum > "$OUT/MANIFEST.sha256" 2>/dev/null

echo "---FILES"; find "$OUT" -type f ! -path "*/.git/*" | wc -l
echo "---SIZE"; du -sh "$OUT"
