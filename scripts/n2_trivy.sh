#!/bin/bash
# Install trivy from the official GitHub release using a multi-connection download.
set -u
LOG=/root/install-trivy.log
exec >"$LOG" 2>&1
set -x

if command -v trivy >/dev/null 2>&1; then echo "SKIP trivy: $(trivy --version | head -1)"; exit 0; fi

TAG=$(curl -fsSL --connect-timeout 20 https://api.github.com/repos/aquasecurity/trivy/releases/latest | jq -r .tag_name)
echo "TAG=$TAG"
[ -n "$TAG" ] && [ "$TAG" != "null" ] || { TAG=v0.60.0; echo "fallback $TAG"; }
VER=${TAG#v}
URL="https://github.com/aquasecurity/trivy/releases/download/${TAG}/trivy_${VER}_Linux-64bit.tar.gz"
echo "URL=$URL"
cd /root || exit 1
rm -f trivy.tar.gz
aria2c -x 8 -s 8 -q --allow-overwrite=true --auto-file-renaming=false -d /root -o trivy.tar.gz "$URL" \
  || curl -fL --retry 3 --connect-timeout 20 -o /root/trivy.tar.gz "$URL"
ls -l /root/trivy.tar.gz
tar -tzf /root/trivy.tar.gz | head -5
tar -C /usr/local/bin -xzf /root/trivy.tar.gz trivy || exit 1
chmod +x /usr/local/bin/trivy
trivy --version | head -3
echo "TRIVY_DONE"
