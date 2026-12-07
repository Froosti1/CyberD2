set +e
echo "=== FIND TOOL MAP ==="
python3 - <<'PY'
B=open('/usr/lib/node_modules/@cyberstrike-io/cyberstrike-linux-x64/bin/cyberstrike','rb').read()
for needle in [b'crlfuzz', b'gobuster', b'whatweb', b'ssrfmap', b'dalfox', b'commix']:
    offs=[]
    p=0
    while True:
        i=B.find(needle,p)
        if i<0: break
        offs.append(i); p=i+1
        if len(offs)>=4: break
    print('%-10s %s' % (needle.decode(), offs))
print()
i=B.find(b'gobuster')
if i>0:
    print('--- context around gobuster ---')
    print(B[max(0,i-600):i+600].decode('utf8','replace'))
PY

echo
echo "=== WAPITI INSTALL (ignore distutils conflict) ==="
pip install --quiet --disable-pip-version-check --ignore-installed blinker wapiti3 2>&1 | tail -6
echo "wapiti=$(command -v wapiti || echo MISSING)"
python3 -m wapiti --version 2>&1 | head -2
python3 -c "import wapiti; print('wapiti module OK')" 2>&1 | head -2
