set +e
echo "=== REGISTRY CONTENT ==="
python3 - <<'PY'
B=open('/usr/lib/node_modules/@cyberstrike-io/cyberstrike-linux-x64/bin/cyberstrike','rb').read()
i=B.find(b'ensure_tools')
print('offset', i)
seg=B[max(0,i-4000):i+4000].decode('utf8','replace')
import re
names=re.findall(r'name:"([a-zA-Z0-9_-]{2,24})"', seg)
if not names:
    names=re.findall(r'"([a-z][a-z0-9_-]{1,20})"', seg)
print('names found:', len(names))
seen=[]
for n in names:
    if n not in seen: seen.append(n)
print(', '.join(seen))
print()
print('--- raw context (1200 chars before) ---')
print(seg[3500:4700])
PY

echo
echo "=== INSTALL WAPITI (Acunetix-like crawler+checks) ==="
pip install --quiet --disable-pip-version-check wapiti3 2>&1 | tail -5
echo "wapiti=$(command -v wapiti || echo MISSING)"
wapiti --version 2>&1 | head -2

echo
echo "=== QUICK SANITY: nuclei can load templates ==="
nuclei -version 2>&1 | head -3
echo "templates=$(find /root/nuclei-templates -name '*.yaml' 2>/dev/null | wc -l)"
