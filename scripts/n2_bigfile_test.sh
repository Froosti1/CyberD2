#!/bin/bash
# Test mirrors on a large .deb, which is what actually matters for the driver install.
PKG="pool/restricted/n/nvidia-graphics-drivers-595/libnvidia-gl-595_595.99.02-0ubuntu0.24.04.1_amd64.deb"
for M in https://mirrors.edge.kernel.org/ubuntu \
         https://mirror.yandex.ru/ubuntu \
         http://ru.archive.ubuntu.com/ubuntu \
         https://mirror.kumi.systems/ubuntu \
         http://archive.ubuntu.com/ubuntu; do
  url="$M/$PKG"
  out=$(timeout 25 curl -s -o /dev/null -w "%{http_code} %{size_download} %{time_total}" --max-time 20 -r 0-8000000 "$url" 2>/dev/null)
  code=$(echo "$out" | cut -d' ' -f1); size=$(echo "$out" | cut -d' ' -f2); tm=$(echo "$out" | cut -d' ' -f3)
  kbs=$(awk -v s="$size" -v t="$tm" 'BEGIN{ if (t>0) printf "%.0f", s/t/1024; else print 0 }')
  printf "%-42s http=%-3s %9s B %6ss %6s KB/s\n" "$M" "$code" "$size" "$tm" "$kbs"
done
