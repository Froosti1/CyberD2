#!/bin/bash
LOG=/root/tools-install.log
: > "$LOG"
exec >> "$LOG" 2>&1
echo "=== START $(date) ==="

export DEBIAN_FRONTEND=noninteractive
echo "--- [1/5] apt: python3-pip sqlmap ---"
apt-get update -qq 2>&1 | tail -2
apt-get install -y -qq python3-pip sqlmap 2>&1 | tail -5
echo "  pip3: $(command -v pip3 || echo НЕТ)"
echo "  sqlmap: $(command -v sqlmap || echo НЕТ)"
echo "  go(apt): $(command -v go || echo НЕТ)"

echo "--- [2/5] Go 1.23 ---"
if [ ! -x /usr/local/go/bin/go ]; then
  cd /tmp
  curl -sSL -o go.tgz https://go.dev/dl/go1.23.4.linux-amd64.tar.gz
  echo "  скачано: $(stat -c%s go.tgz 2>/dev/null) Б"
  rm -rf /usr/local/go
  tar -C /usr/local -xzf go.tgz && echo "  распаковано"
  rm -f go.tgz
fi
export PATH=$PATH:/usr/local/go/bin
/usr/local/go/bin/go version

echo "--- [3/5] Go-утилиты ---"
export GOPATH=/root/go
export GOBIN=/usr/local/bin
export GOFLAGS=-mod=mod
for pkg in \
  github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest \
  github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest \
  github.com/projectdiscovery/httpx/cmd/httpx@latest \
  github.com/hahwul/dalfox/v2@latest ; do
  echo "  --- $pkg"
  timeout 600 /usr/local/go/bin/go install "$pkg" 2>&1 | tail -3
done

echo "--- [4/5] PATH для всех ---"
ln -sf /usr/local/go/bin/go /usr/local/bin/go 2>/dev/null
grep -q '/usr/local/go/bin' /root/.bashrc 2>/dev/null || echo 'export PATH=$PATH:/usr/local/go/bin:/root/go/bin' >> /root/.bashrc

echo "--- [5/5] ИТОГ ---"
for t in go pip3 sqlmap nuclei subfinder httpx dalfox ffuf nmap nikto gobuster wpscan; do
  p=$(command -v $t 2>/dev/null)
  echo "  $t: ${p:-НЕТ}"
done
echo "=== END $(date) ==="
