set +e
echo "=== CHECK ==="
echo "exploit-save=$(ls -l /usr/local/bin/exploit-save 2>/dev/null | wc -l)"
echo "exploit-index=$(ls -l /usr/local/bin/exploit-index 2>/dev/null | wc -l)"
echo "rule15=$(grep -c '^## 15. Exploitation' /root/AGENTS.md 2>/dev/null)"
echo "rules_bytes=$(wc -c < /root/AGENTS.md 2>/dev/null)"

echo
echo "=== INSTALL HELPERS IF MISSING ==="
mkdir -p /root/engagements
cat > /usr/local/bin/exploit-save <<'EOS'
#!/bin/bash
set -u
H="${1:-}"; S="${2:-}"; F="${3:-}"; D="${4:-}"
if [ -z "$H" ] || [ -z "$S" ] || [ -z "$F" ]; then
  echo "usage: exploit-save <host> <slug> <file> [note]"; exit 2
fi
[ -s "$F" ] || { echo "EMPTY_OR_MISSING: $F"; exit 3; }
BASE="/root/engagements/$H/exploits/$S"
mkdir -p "$BASE" || exit 4
NAME=$(basename "$F")
cp -f "$F" "$BASE/$NAME" || exit 5
chmod +x "$BASE/$NAME" 2>/dev/null
REL="$BASE/$NAME"
SHA=$(sha256sum "$REL" | cut -c1-16)
SIZE=$(stat -c %s "$REL")
printf -- '- `%s` | %s | %s B | sha256:%s | %s\n' "$REL" "$S" "$SIZE" "$SHA" "$D" >> "/root/engagements/$H/EXPLOIT-INDEX.md"
echo "SAVED $REL"
echo "SIZE $SIZE  SHA $SHA"
EOS
chmod +x /usr/local/bin/exploit-save

cat > /usr/local/bin/exploit-index <<'EOS'
#!/bin/bash
set -u
H="${1:-}"
[ -z "$H" ] && { echo "usage: exploit-index <host>"; exit 2; }
ROOT="/root/engagements/$H"
[ -d "$ROOT/exploits" ] || { echo "NO_EXPLOITS_DIR: $ROOT/exploits"; exit 3; }
OUT="$ROOT/EXPLOIT-INDEX.md"
{
  echo "# Exploit index: $H"
  echo
  echo "Generated: $(date -Is)"
  echo
  echo '| file | size | sha256 |'
  echo '|---|---|---|'
  find "$ROOT/exploits" -type f -printf '%p\n' 2>/dev/null | sort | while read -r f; do
    printf '| `%s` | %s B | %s |\n' "$f" "$(stat -c %s "$f")" "$(sha256sum "$f" | cut -c1-16)"
  done
} > "$OUT"
echo "REBUILT $OUT ($(find "$ROOT/exploits" -type f 2>/dev/null | wc -l) files)"
EOS
chmod +x /usr/local/bin/exploit-index
echo "installed: $(ls -l /usr/local/bin/exploit-save /usr/local/bin/exploit-index 2>/dev/null | wc -l)/2"

echo
echo "=== RULE 15 ==="
python3 - <<'PY'
import io, os
BLOCK = """
## 15. Exploitation and PoC files are mandatory
Миссия не считается полной, пока уязвимость не эксплуатирована и PoC не сохранён файлом.
1. После подтверждения уязвимости выполни эксплуатацию. Только read-only: не меняй данные на цели.
2. Сохрани PoC: `write` в `/tmp/poc_<slug>.<ext>`, затем
   `exploit-save <host> <slug> /tmp/poc_<slug>.<ext> "<что доказывает>"`.
3. PoC должен быть воспроизводимым: точная команда (curl, sqlmap, python) с реальными
   параметрами и ожидаемый вывод. Никаких заглушек и `<placeholders>`.
4. В report_vulnerability в поле poc укажи путь сохранённого файла и что он доказывает.
5. Для находок без активной эксплуатации сохрани команду-доказательство тем же способом.
6. Финал миссии: `write` отчёт в `/root/engagements/<host>/REPORT.md` — таблица
   «находка | severity | PoC-файл | как воспроизвести» плюс раздел Impact.
"""
for p in ['/AGENTS.md','/root/AGENTS.md','/.config/cyberstrike/AGENTS.md','/root/.config/cyberstrike/AGENTS.md']:
    if not os.path.exists(p):
        print('missing', p); continue
    t = io.open(p, encoding='utf-8').read()
    if '## 15. Exploitation and PoC files are mandatory' in t:
        print('ok', p, len(t.encode()), 'bytes'); continue
    new = t.rstrip() + '\n' + BLOCK
    io.open(p,'w',encoding='utf-8').write(new)
    print('updated', p, len(new.encode()), 'bytes')
PY

echo
echo "=== SELFTEST ==="
printf '#!/bin/bash\necho selftest\n' > /tmp/poc_selftest.sh
exploit-save _selftest smoke /tmp/poc_selftest.sh "helper self-test" 2>&1
exploit-index _selftest 2>&1
rm -rf /root/engagements/_selftest /tmp/poc_selftest.sh
echo "cleaned=yes"

echo
echo "=== MISSION PROGRESS ==="
DB=/root/.local/share/cyberstrike/cyberstrike.db
S=$(sqlite3 -noheader "$DB" "select id from session order by time_created desc limit 1;" 2>/dev/null)
echo "session=$S"
echo "runners=$(pgrep -fc cs-run.sh) api=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4096/session)"
timeout 10 sqlite3 -cmd ".timeout 3000" "$DB" "select coalesce(json_extract(data,'\$.tool'),'?')||' x'||count(*) from part where session_id='$S' and json_extract(data,'\$.type')='tool' group by 1;" 2>&1
