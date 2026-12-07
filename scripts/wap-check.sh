set +e
echo "=== WAPITI ==="
head -3 /usr/local/bin/wapiti 2>/dev/null
echo "--- shebang ---"
head -1 /usr/local/bin/wapiti
echo "--- direct run ---"
/usr/local/bin/wapiti --version 2>&1 | head -3
echo "--- via that interpreter ---"
IP=$(head -1 /usr/local/bin/wapiti | sed 's|^#!||')
echo "interpreter=$IP"
$IP -c "import wapiti; print('module OK')" 2>&1 | head -2

echo
echo "=== TOOL REGISTRY MAP (region 116865000..116867500) ==="
python3 - <<'PY'
B=open('/usr/lib/node_modules/@cyberstrike-io/cyberstrike-linux-x64/bin/cyberstrike','rb').read()
seg=B[116864800:116868200].decode('utf8','replace')
print(seg)
PY
