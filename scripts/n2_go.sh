#!/bin/bash
# Install official Go toolchain on 194.247.183.45
set -u
V=1.24.2
LOG=/root/install-go.log
exec >"$LOG" 2>&1
set -x

if [ -x /usr/local/go/bin/go ]; then
  echo "Go already present: $(/usr/local/go/bin/go version)"
else
  cd /root || exit 1
  rm -f /root/go.tgz
  aria2c -x 8 -s 8 -q --allow-overwrite=true --auto-file-renaming=false \
    -d /root -o go.tgz "https://go.dev/dl/go${V}.linux-amd64.tar.gz" \
    || curl -fL --retry 3 --connect-timeout 20 -o /root/go.tgz "https://go.dev/dl/go${V}.linux-amd64.tar.gz"
  ls -l /root/go.tgz
  rm -rf /usr/local/go
  tar -C /usr/local -xzf /root/go.tgz || exit 1
fi

ln -sf /usr/local/go/bin/go /usr/bin/go
ln -sf /usr/local/go/bin/gofmt /usr/bin/gofmt
printf 'export PATH=$PATH:/usr/local/go/bin:/root/go/bin\n' > /etc/profile.d/go.sh
chmod 644 /etc/profile.d/go.sh
mkdir -p /root/go/bin
export PATH=$PATH:/usr/local/go/bin:/root/go/bin
go version
go env GOPATH GOMODCACHE
echo "GO_INSTALL_DONE rc=$?"
