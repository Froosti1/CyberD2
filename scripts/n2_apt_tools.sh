#!/bin/bash
# Install classic pentest tooling from Ubuntu archives, one package at a time.
set -u
export DEBIAN_FRONTEND=noninteractive
LOG=/root/install-apt-tools.log
: >"$LOG"
exec 3>&1
{
  echo "=== apt-get update $(date -Is)"
  apt-get update -y >>"$LOG" 2>&1 && echo "update OK" || echo "update FAILED"

  PKGS="nmap nikto whatweb gobuster ffuf sqlmap hydra masscan smbclient enum4linux wafw00f wpscan amass dirb dnsutils netcat-openbsd whois sslscan seclists exploitdb whatweb hashcat john nuclei"
  for p in $PKGS; do
    if dpkg -s "$p" >/dev/null 2>&1; then
      echo "SKIP $p (already installed)"
      continue
    fi
    if apt-get install -y --no-install-recommends "$p" >>"$LOG" 2>&1; then
      echo "OK   $p"
    else
      echo "FAIL $p"
    fi
  done
  echo "=== apt tools done $(date -Is)"
} | tee -a "$LOG"
