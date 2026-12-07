#!/bin/bash
# Decide whether wondertech.ua reflects the request URI with HTML escaping.
# Clients like curl/libcurl encode  " < >  before sending, so the reflection
# never sees the raw bytes. openssl s_client sends the exact bytes we give it.
HOST=wondertech.ua
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'

probe() {
  label="$1"; path="$2"
  out="/root/wt_raw_${label}.txt"
  : > "$out"
  for i in 1 2 3 4 5 6 7 8; do
    { printf 'GET %s HTTP/1.1\r\nHost: %s\r\nUser-Agent: %s\r\nAccept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8\r\nAccept-Language: ru-RU,ru;q=0.9,en;q=0.8\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n' "$path" "$HOST" "$UA"; sleep 3; } \
      | timeout 45 openssl s_client -quiet -connect "$HOST:443" -servername "$HOST" > "$out" 2>/dev/null
    size=$(stat -c%s "$out" 2>/dev/null || echo 0)
    if [ "$size" -gt 5000 ] && grep -q 'HTTP/1.1 ' "$out"; then
      echo "=== $label : OK on attempt $i, $size bytes"
      echo "--- request line sent:"
      printf 'GET %s HTTP/1.1\n' "$path"
      echo "--- status:"
      grep -m1 -o 'HTTP/1.1 [0-9][0-9][0-9] [^\r]*' "$out"
      echo "--- token context in body:"
      grep -a -o -m3 '.\{110\}wx7q[12]z.\{80\}' "$out" | tr -d '\r'
      echo "--- escaped forms present:"
      for e in '&quot;' '&lt;' '&gt;' '&#34;' '%22' '%3C'; do
        printf '  %-7s %s\n' "$e" "$(grep -a -c -F "$e" "$out")"
      done
      echo
      return 0
    fi
    echo "  attempt $i for $label: $size bytes, no HTTP status yet" >&2
    sleep $((i * 2))
  done
  echo "=== $label : FAILED after 8 attempts"
  return 1
}

echo "### curl diagnostic: what does libcurl actually put on the wire?"
timeout 40 curl -s -o /dev/null -v --path-as-is --max-redirs 0 \
  "https://$HOST/;\"wx9diag" 2>&1 | grep -E '^> (GET|Host)' | head -3
echo

probe rawquote '/;"wx7q1z'
probe rawtag   '/<wx7q2z>'
