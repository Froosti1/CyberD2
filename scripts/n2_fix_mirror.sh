#!/bin/bash
# archive.ubuntu.com became unreachable; repoint apt to de.archive.ubuntu.com and retry failures.
set -u
LOG=/root/fix-mirror.log
exec >"$LOG" 2>&1
set -x

while pgrep -f 'apt-get install' >/dev/null; do sleep 5; done

TS=$(date +%Y%m%d-%H%M%S)
mkdir -p /root/backup
for f in /etc/apt/sources.list /etc/apt/sources.list.d/ubuntu.sources; do
  [ -f "$f" ] || continue
  cp -a "$f" "/root/backup/$(basename "$f").$TS"
  sed -i -E 's|https?://(archive|security)\.ubuntu\.com/ubuntu|http://de.archive.ubuntu.com/ubuntu|g' "$f"
done

echo "--- active sources"
grep -rhE '^(deb|URIs)' /etc/apt/sources.list /etc/apt/sources.list.d/*.sources 2>/dev/null | head -10

apt-get update -y -o Acquire::Retries=5 -o Acquire::http::Timeout=30 || echo "update rc=$?"

PKGS="whatweb ruby wpscan enum4linux wafw00f seclists exploitdb sslscan dirb masscan hydra sqlmap smbclient"
for p in $PKGS; do
  if dpkg -s "$p" >/dev/null 2>&1; then echo "SKIP $p"; continue; fi
  if apt-get install -y --no-install-recommends -o Acquire::Retries=5 -o Acquire::http::Timeout=30 "$p" >/dev/null 2>&1; then
    echo "OK   $p"
  else
    echo "FAIL $p"
  fi
done
echo "MIRROR_FIX_DONE"
