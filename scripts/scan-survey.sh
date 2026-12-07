set +e
echo "########## 1. SERVICE ##########"
echo "cyberstrike=$(systemctl is-active cyberstrike)"
echo "api=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4096/session)"
echo "runners=$(pgrep -fc cs-run.sh) load=$(cut -d' ' -f1-3 /proc/loadavg)"
echo "disk=$(df -h / | tail -1 | awk '{print $4" free"}')"

echo
echo "########## 2. ACUNETIX PRESENT? ##########"
command -v acunetix 2>/dev/null || echo "no acunetix binary"
ls -d /opt/acunetix /usr/local/acunetix /home/*/acunetix 2>/dev/null
docker images 2>/dev/null | grep -i acunetix || echo "no acunetix docker image"
echo "--- listen 13443/3443 (Acunetix default) ---"
ss -lntp 2>/dev/null | grep -E ':13443|:3443' || echo "nothing on 13443/3443"

echo
echo "########## 3. SCANNERS AVAILABLE ##########"
for t in nuclei nikto wapiti sqlmap ffuf dalfox xsstrike whatweb nmap gobuster dirsearch zap.sh zaproxy wpscan commix tplmap; do
  p=$(command -v "$t" 2>/dev/null)
  printf '  %-12s %s\n' "$t" "${p:-MISSING}"
done

echo
echo "########## 4. NUCLEI TEMPLATES ##########"
for d in /root/nuclei-templates /root/.local/nuclei-templates /usr/share/nuclei-templates; do
  [ -d "$d" ] && echo "  $d -> $(find "$d" -name '*.yaml' 2>/dev/null | wc -l) templates"
done

echo
echo "########## 5. DOCKER ##########"
docker ps --format '{{.Names}} {{.Image}} {{.Status}}' 2>/dev/null | head -10
echo "images=$(docker images -q 2>/dev/null | wc -l)"

echo
echo "########## 6. PYTHON SCANNER LIBS ##########"
python3 - <<'PY'
mods=['wapiti','requests','bs4','urllib3','lxml','yaml','curl_cffi']
for m in mods:
    try:
        __import__(m); print('  %-10s OK' % m)
    except Exception:
        print('  %-10s missing' % m)
PY

echo
echo "########## 7. TOOL REGISTRY (что AI видит через ensure_tools) ##########"
B=/usr/lib/node_modules/@cyberstrike-io/cyberstrike-linux-x64/bin/cyberstrike
grep -aoc 'ensure_tools' "$B" 2>/dev/null | sed 's/^/ensure_tools_occurrences=/'
grep -aoc 'Tool check:' "$B" 2>/dev/null | sed 's/^/toolcheck_/='
