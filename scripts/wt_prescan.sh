#!/bin/bash
# Прескан wondertech.ua (Joomla + JSHOPPING, Cloudflare).
# Только чтение: GET/HEAD, без эксплуатации. Ограничено по времени и частоте.
set -u
HOST="https://wondertech.ua"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
OUT="/root/wt"
mkdir -p "$OUT"

req() { # req <path> <label>
  local p="$1" lbl="${2:-$1}"
  local r
  r=$(curl -sS -o /dev/null -A "$UA" --max-time 20 \
        -w "%{http_code} %{size_download} %{content_type} %{redirect_url}" \
        "$HOST$p" 2>/dev/null)
  printf "%-52s %s\n" "$lbl" "$r"
  sleep 0.2
}

echo "=== 1. HTTP -> HTTPS ==="
curl -sS -o /dev/null -A "$UA" --max-time 20 -w "http:// -> %{http_code} redirect=%{redirect_url}\n" http://wondertech.ua/ 2>&1
curl -sS -o /dev/null -A "$UA" --max-time 20 -w "www     -> %{http_code} redirect=%{redirect_url}\n" https://www.wondertech.ua/ 2>&1

echo
echo "=== 2. TLS версии ==="
for v in tls1 tls1_1 tls1_2 tls1_3; do
  copt=""
  [ "$v" = "tls1" ] && copt="-cipher DEFAULT@SECLEVEL=0"
  [ "$v" = "tls1_1" ] && copt="-cipher DEFAULT@SECLEVEL=0"
  res=$(echo | timeout 15 openssl s_client -connect wondertech.ua:443 -servername wondertech.ua -$v $copt 2>&1)
  proto=$(echo "$res" | grep -m1 "^ *Protocol *:" | sed 's/.*: *//')
  cipher=$(echo "$res" | grep -m1 "^ *Cipher *:" | sed 's/.*: *//')
  if [ -n "$proto" ]; then
    printf "%-8s ПРИНЯТ  %s / %s\n" "$v" "$proto" "$cipher"
  else
    printf "%-8s отказ\n" "$v"
  fi
done
echo "-- сертификат --"
echo | timeout 15 openssl s_client -connect wondertech.ua:443 -servername wondertech.ua 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName 2>/dev/null | sed 's/^/   /'

echo
echo "=== 3. Реакция на сканерский UA ==="
for ua in "nuclei/3.0" "sqlmap/1.8" "Nikto/2.5" "curl/8.5.0" ""; do
  r=$(curl -sS -o /dev/null -A "$ua" --max-time 20 -w "%{http_code} %{size_download}" "$HOST/" 2>/dev/null)
  printf "  UA=%-14s -> %s\n" "${ua:-<empty>}" "$r"
  sleep 0.3
done

echo
echo "=== 4. Точки Joomla/JSHOPPING ==="
for p in /administrator/ /administrator/index.php /api/ /README.txt /htaccess.txt /web.config.txt \
         /configuration.php /configuration.php-dist /robots.txt /sitemap.xml \
         /administrator/manifests/files/joomla.xml /language/en-GB/en-GB.xml /language/en-GB/langmetadata.xml \
         /components/com_jshopping/ /components/com_jshopping/jshopping.php \
         /index.php?option=com_jshopping /index.php?option=com_users\&view=login \
         /index.php?option=com_search /index.php?option=com_finder\&view=search \
         /tmpl/ /templates/ /templates/system/css/system.css /media/system/js/core.js \
         /administrator/templates/atum/css/template.css /libraries/vendor/autoload.php \
         /bin/ /cache/ /logs/ /tmp/ /backups/ /.git/config /.env /.htaccess /web.config \
         /phpinfo.php /info.php /test.php /shell.php /xmlrpc.php /wp-login.php; do
  req "$p"
done

echo
echo "=== 5. Методы ==="
for m in OPTIONS TRACE PUT DELETE PATCH; do
  r=$(curl -sS -o /dev/null -A "$UA" --max-time 20 -X "$m" -w "%{http_code} allow=%header{allow}" "$HOST/" 2>/dev/null)
  printf "  %-8s -> %s\n" "$m" "$r"
  sleep 0.3
done

echo
echo "=== 6. Host-заголовок ==="
curl -sS -o /dev/null -A "$UA" --max-time 20 -H "Host: evil.example" -w "  Host evil -> %{http_code} %{size_download}\n" "$HOST/" 2>&1

echo
echo "готово: $(date -u)"
