#!/bin/bash
# Build ProjectDiscovery + crawler tooling with Go on 194.247.183.45
set -u
export PATH=$PATH:/usr/local/go/bin:/root/go/bin
export CGO_ENABLED=0
LOG=/root/install-go-tools.log
exec >"$LOG" 2>&1
set -x

inst() {
  name="$1"; pkg="$2"
  echo "=== $name"
  if [ -x "/root/go/bin/$name" ]; then echo "SKIP $name"; return 0; fi
  if timeout 900 /usr/local/go/bin/go install "$pkg"; then echo "OK   $name"; else echo "FAIL $name"; fi
}

inst nuclei           github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest
inst httpx            github.com/projectdiscovery/httpx/cmd/httpx@latest
inst subfinder        github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
inst naabu            github.com/projectdiscovery/naabu/v2/cmd/naabu@latest
inst dnsx             github.com/projectdiscovery/dnsx/cmd/dnsx@latest
inst katana           github.com/projectdiscovery/katana/cmd/katana@latest
inst interactsh-client github.com/projectdiscovery/interactsh/cmd/interactsh-client@latest
inst cvemap           github.com/projectdiscovery/cvemap/cmd/cvemap@latest
inst gospider         github.com/jaeles-project/gospider@latest
inst ffuf             github.com/ffuf/ffuf/v2@latest
inst gobuster         github.com/OJ/gobuster/v3@latest
inst assetfinder      github.com/tomnomnom/assetfinder@latest
inst waybackurls      github.com/tomnomnom/waybackurls@latest

ls -l /root/go/bin | head -30
echo "GO_TOOLS_DONE $(date -Is)"
