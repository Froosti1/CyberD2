#!/bin/bash
# Verify every installed offensive tool answers a version/help probe.
set -u
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/root/go/bin
LOG=/root/verify-tools.log
: >"$LOG"

probe() {
  name="$1"; shift
  path=$(command -v "$name" 2>/dev/null)
  if [ -z "$path" ]; then
    printf '%-18s MISSING\n' "$name" | tee -a "$LOG"
    return
  fi
  out=$(timeout 45 "$@" 2>&1 | head -2 | tr '\n' ' ' | cut -c1-90)
  printf '%-18s %-28s %s\n' "$name" "$path" "$out" | tee -a "$LOG"
}

probe nmap              nmap --version
probe nikto             nikto -Version
probe whatweb           whatweb --version
probe gobuster          gobuster version
probe ffuf              ffuf -V
probe sqlmap            sqlmap --version
probe hydra             hydra -h
probe masscan           masscan --version
probe smbclient         smbclient --version
probe enum4linux-ng     enum4linux-ng --version
probe wafw00f           wafw00f --version
probe wpscan            wpscan --version
probe dirb              dirb
probe sslscan           sslscan --version
probe dig               dig -v
probe nuclei            nuclei -version
probe httpx             httpx -version
probe subfinder         subfinder -version
probe naabu             naabu -version
probe dnsx              dnsx -version
probe katana            katana -version
probe gospider          gospider --version
probe interactsh-client interactsh-client -version
probe cvemap            cvemap -version
probe trivy             trivy --version
probe dirsearch         dirsearch --version
probe arjun             arjun --version
probe curl              curl --version

echo "--- wordlists"
ls -d /usr/share/seclists/* 2>/dev/null | head -8
echo "VERIFY_DONE"
