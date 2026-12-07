#!/bin/bash
# P0: output budget, default model, idempotent bundle patch, VRAM conflicts.
set -u
LOG=/root/p0-apply.log
exec >"$LOG" 2>&1
set -x

echo "=== P0 apply $(date -Is)"

echo "--- 1. config: limits + defaults"
python3 /root/cs_p0_cfg.py || exit 1

echo "--- 2. idempotent bundle patch"
install -m 750 /root/cs_patch_bundle.py /root/cs_patch_bundle.py
python3 /root/cs_patch_bundle.py --ensure
echo "patch_rc=$?"

mkdir -p /etc/systemd/system/cyberstrike.service.d
cat > /etc/systemd/system/cyberstrike.service.d/10-bundle-patch.conf <<'CONF'
[Service]
# Keep the panel usable after a package upgrade overwrites assets/index-*.js.
ExecStartPre=-/usr/bin/python3 /root/cs_patch_bundle.py --ensure
CONF

echo "--- 3. VRAM conflict guards"
mkdir -p /etc/systemd/system/llama-glm53.service.d /etc/systemd/system/ollama.service.d
cat > /etc/systemd/system/llama-glm53.service.d/20-conflicts.conf <<'CONF'
[Unit]
Conflicts=ollama.service
After=ollama.service
CONF
cat > /etc/systemd/system/ollama.service.d/20-conflicts.conf <<'CONF'
[Unit]
Conflicts=llama-glm53.service
CONF

systemctl daemon-reload

echo "--- 4. restart panel"
systemctl restart cyberstrike
sleep 8
systemctl is-active cyberstrike
curl -sk -o /dev/null -w 'panel=%{http_code}\n' -u cyberstrike:${PANEL_PASSWORD:-CHANGE_ME} https://127.0.0.1:8773/

echo "--- 5. verify config in API"
curl -s -u cyberstrike:${PANEL_PASSWORD:-CHANGE_ME} http://127.0.0.1:4096/config/providers \
 | python3 -c 'import sys,json
d=json.load(sys.stdin)
for p in d["providers"]:
    print(p["id"], [(k, v.get("limit")) for k,v in p.get("models",{}).items()])'

echo "--- 6. bundle state"
grep -o 'assets/index-[A-Za-z0-9_-]*\.js' /opt/cyberstrike/web/index.html
grep -c 'I()?.review?.mode' /opt/cyberstrike/web/assets/index-*.js | tail -3

echo "=== P0 done $(date -Is)"
