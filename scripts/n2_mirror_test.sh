#!/bin/bash
# Measure download speed from candidate Ubuntu mirrors.
FILE=/ubuntu/dists/noble/Release
for M in http://archive.ubuntu.com \
         http://security.ubuntu.com \
         https://mirror.yandex.ru \
         http://mirror.truenetwork.ru \
         https://mirrors.edge.kernel.org \
         http://ru.archive.ubuntu.com \
         https://mirror.kumi.systems \
         https://ubuntu.mirrora.net; do
  url="$M$FILE"
  out=$(timeout 30 curl -s -o /dev/null -w "%{http_code} %{size_download} %{time_total}" "$url" 2>/dev/null)
  code=$(echo "$out" | cut -d' ' -f1)
  size=$(echo "$out" | cut -d' ' -f2)
  tm=$(echo "$out" | cut -d' ' -f3)
  kbs=$(awk -v s="$size" -v t="$tm" 'BEGIN{ if (t>0) printf "%.0f", s/t/1024; else print 0 }')
  printf "%-34s http=%-3s %8s B  %6ss  %6s KB/s\n" "$M" "$code" "$size" "$tm" "$kbs"
done
