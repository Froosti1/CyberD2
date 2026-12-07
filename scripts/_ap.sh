set -u
BIN=/usr/lib/node_modules/@cyberstrike-io/cyberstrike-linux-x64/bin/cyberstrike
DB=/root/.local/share/cyberstrike/cyberstrike.db

echo "=== 1. rebuild gate (n>1) ==="
python3 /root/_p6.py 2>&1 | head -6

echo "=== 2. stop service and install ==="
systemctl stop cyberstrike
sleep 2
cp -f "$BIN" "$BIN.bak-pregate3-$(date +%Y%m%d-%H%M%S)"
install -m 755 /root/p3/cyberstrike.new "$BIN"
echo "installed_size=$(stat -c %s "$BIN")"
systemctl start cyberstrike
sleep 12
echo "service=$(systemctl is-active cyberstrike)"
echo "api=$(curl -s -o /dev/null -w '%{http_code}' -m 10 http://127.0.0.1:4096/session)"

echo "=== 3. trigger semantics test on scratch db ==="
python3 - <<'PY'
import sqlite3, os
p='/root/p3/t.db'
[os.remove(p) for _ in [0] if os.path.exists(p)]
c=sqlite3.connect(p)
c.execute('create table request(id text primary key, session_id text, key_hash text, response_status int)')
c.execute('create unique index ux on request(session_id,key_hash)')
c.execute('''create trigger t before insert on request
when new.response_status between 200 and 399
 and exists(select 1 from request where session_id=new.session_id and key_hash=new.key_hash and response_status>=400)
begin
  delete from request where session_id=new.session_id and key_hash=new.key_hash and response_status>=400;
end''')
c.execute("insert into request values('1','s','h',502)")
try:
    c.execute("insert into request values('2','s','h',200)")
    saved='inserted'
except Exception as e:
    saved='blocked: '+str(e)[:60]
rows=c.execute('select id,response_status from request').fetchall()
print('result:', saved, '| rows:', rows)
print('VERDICT:', 'OK' if rows==[('2',200)] else 'FAIL')
PY

echo "=== 4. apply trigger to live db ==="
sqlite3 "$DB" "CREATE TRIGGER IF NOT EXISTS request_retry_win BEFORE INSERT ON request WHEN NEW.response_status BETWEEN 200 AND 399 AND EXISTS (SELECT 1 FROM request WHERE session_id=NEW.session_id AND key_hash=NEW.key_hash AND response_status>=400) BEGIN DELETE FROM request WHERE session_id=NEW.session_id AND key_hash=NEW.key_hash AND response_status>=400; END;" && echo trigger_ok
sqlite3 "$DB" "select name from sqlite_master where type='trigger';"

echo "=== 5. persist trigger at boot ==="
cat > /root/cs-trigger.sh <<'SH'
#!/bin/bash
DB=/root/.local/share/cyberstrike/cyberstrike.db
for i in 1 2 3 4 5 6 7 8 9 10; do
  [ -f "$DB" ] && break
  sleep 2
done
sqlite3 "$DB" "CREATE TRIGGER IF NOT EXISTS request_retry_win BEFORE INSERT ON request WHEN NEW.response_status BETWEEN 200 AND 399 AND EXISTS (SELECT 1 FROM request WHERE session_id=NEW.session_id AND key_hash=NEW.key_hash AND response_status>=400) BEGIN DELETE FROM request WHERE session_id=NEW.session_id AND key_hash=NEW.key_hash AND response_status>=400; END;"
SH
chmod +x /root/cs-trigger.sh
printf '%s\n' '[Unit]' 'Description=Reapply CyberStrike request retry trigger' 'After=cyberstrike.service' '' '[Service]' 'Type=oneshot' 'ExecStart=/root/cs-trigger.sh' 'RemainAfterExit=yes' '' '[Install]' 'WantedBy=multi-user.target' > /etc/systemd/system/cs-trigger.service
systemctl daemon-reload
systemctl enable --now cs-trigger.service >/dev/null 2>&1
echo "cs_trigger=$(systemctl is-active cs-trigger)"

echo "=== 6. config: doom_loop deny ==="
python3 - <<'PY'
import io,re
p='/root/.config/cyberstrike/cyberstrike.jsonc'
t=io.open(p,encoding='utf-8').read()
n=t.replace('"doom_loop": "allow"','"doom_loop": "deny"')
if n!=t:
    io.open(p,'w',encoding='utf-8').write(n); print('doom_loop -> deny')
else:
    print('doom_loop unchanged:', '"doom_loop": "deny"' in t)
PY
grep -n 'doom_loop' /root/.config/cyberstrike/cyberstrike.jsonc

echo "=== 7. rules ==="
python3 - <<'PY'
import io, os
BLOCK = """
## 14. Text evidence is allowed; retries are not
Если для находки нет захвата 2xx/3xx на её пути, оформляй её с evidence_request_ids: []
и текстовым evidence (команда + вывод). Пустой список допустим — это не отказ.
После двух отказов report_vulnerability по одному эндпоинту инструмент блокирует его
до конца сессии: не повторяй, не переименовывай путь — переходи к следующей гипотезе.
"""
for p in ['/AGENTS.md','/root/AGENTS.md','/.config/cyberstrike/AGENTS.md','/root/.config/cyberstrike/AGENTS.md']:
    if not os.path.exists(p):
        print('missing', p); continue
    t=io.open(p,encoding='utf-8').read()
    if '## 14. Text evidence is allowed' in t:
        print('skip', p); continue
    io.open(p,'w',encoding='utf-8').write(t.rstrip()+'\n'+BLOCK)
    print('updated', p, len((t.rstrip()+'\n'+BLOCK).encode()))
PY

echo "=== 8. state ==="
echo "service=$(systemctl is-active cyberstrike) shim=$(systemctl is-active ollama-shim) api=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4096/session)"
echo "markers: n>1=$(grep -aoc 'if(n>1&&H.evidence_request_ids' "$BIN") text_ev=$(grep -aoc 'Capture IDs; \[\] allowed.' "$BIN")"
