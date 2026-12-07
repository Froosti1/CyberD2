#!/bin/bash
echo "===== IDENTITY"
hostname; cat /etc/os-release | head -4; uname -r
echo "===== HARDWARE"
nproc; free -h | head -2; df -hT / | tail -1
lscpu | grep -E "^(Model name|Vendor|CPU\(s\)|Thread|Core|Socket)" | head -6
echo "===== GPU"
if command -v nvidia-smi >/dev/null 2>&1; then nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; else echo "NO_GPU"; fi
lspci 2>/dev/null | grep -i -E "vga|3d|display" | head -3 || echo "no lspci"
echo "===== ROOT FILES"
ls -la /root/ 2>&1 | head -20
echo "--- CYBER"; file /root/CYBER /root/CYBER.pub 2>&1; head -2 /root/CYBER 2>/dev/null; cat /root/CYBER.pub 2>/dev/null | head -2
echo "===== TOOLS"
for t in node npm npx python3 pip3 git curl jq sqlite3 nginx ollama docker go nmap nuclei ffuf sqlmap nikto whatweb hydra; do
  p=$(command -v "$t" 2>/dev/null)
  if [ -n "$p" ]; then printf "%-10s %s\n" "$t" "$p"; else printf "%-10s -\n" "$t"; fi
done
echo "===== VERSIONS"
node -v 2>/dev/null | sed 's/^/node /'
npm -v 2>/dev/null | sed 's/^/npm /'
python3 -V 2>/dev/null
go version 2>/dev/null
echo "===== APT"
apt-get -s upgrade 2>/dev/null | grep -E "^[0-9]+ upgraded" || echo "sim: n/a"
ls -l /var/lib/apt/periodic/ 2>/dev/null | head -5
grep -h -E "^deb " /etc/apt/sources.list /etc/apt/sources.list.d/*.sources 2>/dev/null | head -5
echo "===== SERVICES RUNNING"
systemctl list-units --type=service --state=running --no-pager --no-legend | awk '{print $1}' | head -15
echo "===== FIREWALL"
ufw status 2>/dev/null | head -3 || echo "no ufw"
iptables -S 2>/dev/null | head -5 || echo "no iptables rules"
echo "===== DISK FREE"
df -h | head -8
echo "===== DONE"
