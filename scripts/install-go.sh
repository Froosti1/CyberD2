#!/bin/bash
export GOBIN=/usr/local/bin
export GOPATH=/root/go
export PATH=$GOBIN:$PATH:/usr/local/go/bin
LOG=/root/go-tools.log
: > $LOG
say(){ echo "[$(date +%H:%M:%S)] $*" >> $LOG; echo "[$(date +%H:%M:%S)] $*"; }

say "=== СТАРТ GO-ИНСТРУМЕНТОВ (GOBIN=$GOBIN) ==="
go version >> $LOG 2>&1

install_go(){
  name="$1"; pkg="$2"
  if command -v "$name" >/dev/null 2>&1; then say "SKIP $name (уже есть)"; return; fi
  say ">>> $name : $pkg"
  if go install "$pkg" >> $LOG 2>&1; then
    if command -v "$name" >/dev/null 2>&1; then say "OK   $name"; else say "WARN $name собран, но не в PATH"; fi
  else
    say "FAIL $name"
  fi
}

install_go katana     "github.com/projectdiscovery/katana/cmd/katana@latest"
install_go gau        "github.com/lc/gau/v2/cmd/gau@latest"
install_go waybackurls "github.com/tomnomnom/waybackurls@latest"
install_go hakrawler  "github.com/hakluke/hakrawler@latest"
install_go gospider   "github.com/jaeles-project/gospider@latest"
install_go crlfuzz    "github.com/dwisiswant0/crlfuzz/cmd/crlfuzz@latest"
install_go amass      "github.com/owasp-amass/amass/v4/cmd/amass@latest"
install_go gobuster   "github.com/OJ/gobuster/v3@latest"
install_go dnsx       "github.com/projectdiscovery/dnsx/cmd/dnsx@latest"
install_go naabu      "github.com/projectdiscovery/naabu/v2/cmd/naabu@latest"

say "=== ИТОГ GO ==="
for t in katana gau waybackurls hakrawler gospider crlfuzz amass gobuster dnsx naabu; do
  command -v $t >/dev/null 2>&1 && say "  [OK] $t" || say "  [--] $t"
done
say "=== ГОТОВО ==="
