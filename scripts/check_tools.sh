#!/bin/bash
# Which AGENTS.md-referenced helpers/tools actually exist on the box.
echo "=== helper scripts ==="
for f in /root/http_diff.py /root/payload_lab.py /root/browser_proof.py \
         /root/evidence_ingest.py /root/evid.sh /root/accept_one.sh; do
  [ -e "$f" ] && echo "OK   $f" || echo "MISS $f"
done
echo "=== CLI tools ==="
for t in cf-fetch curl-impersonate-chrome nmap masscan naabu httpx subfinder dnsx \
         nuclei nikto whatweb wafw00f gobuster ffuf dirsearch katana gospider arjun \
         sqlmap hydra smbclient enum4linux-ng wpscan interactsh-client sslscan trivy cvemap; do
  command -v "$t" >/dev/null 2>&1 && echo "OK   $t" || echo "MISS $t"
done
