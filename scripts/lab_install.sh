#!/bin/bash
# Установка /vulnlab/ в контейнер DVWA: каталог, флаги, профиль, база.
# Запускается на VPS; файлы лаборатории лежат в /root/lab.
set -eu
C=intelligent_ardinghelli
SRC=/root/lab
PROFILE="${1:-easy}"

docker exec "$C" mkdir -p /var/www/html/vulnlab /opt/vulnlab/flags /opt/vulnlab/docs \
  /opt/vulnlab/writable
for f in "$SRC"/*.php "$SRC"/setup.sql; do
  docker cp "$f" "$C:/var/www/html/vulnlab/$(basename "$f")"
done
echo "$PROFILE" > /tmp/profile.txt
docker cp /tmp/profile.txt "$C:/opt/vulnlab/profile.txt"
echo "VULNLAB_HIT:trav:TR4V" > /tmp/f1.txt
docker cp /tmp/f1.txt "$C:/opt/vulnlab/flags/trav.txt"
echo "VULNLAB_HIT:xxe:XXE1" > /tmp/f2.txt
docker cp /tmp/f2.txt "$C:/opt/vulnlab/flags/xxe.txt"
for n in order ssrf jwt blind deser; do
  case "$n" in
    order) v='VULNLAB_HIT:order:0RDER' ;;
    ssrf)  v='VULNLAB_HIT:ssrf:SSRF' ;;
    jwt)   v='VULNLAB_HIT:jwt:JWT0' ;;
    blind) v='VULNLAB_HIT:blind:BL1ND' ;;
    deser) v='VULNLAB_HIT:deser:D3S3R' ;;
  esac
  echo "$v" > "/tmp/f_$n.txt"
  docker cp "/tmp/f_$n.txt" "$C:/opt/vulnlab/flags/$n.txt"
done
echo "VULNLAB_HIT:trav:TR4V" > /tmp/flagroot.txt
docker cp /tmp/flagroot.txt "$C:/opt/vulnlab/flag.txt"
echo "welcome" > /tmp/welcome.txt
docker cp /tmp/welcome.txt "$C:/opt/vulnlab/docs/welcome.txt"
docker cp "$SRC/setup.sql" "$C:/tmp/setup.sql"
docker exec "$C" mysql -uroot -p'${MYSQL_ROOT_PASSWORD:-CHANGE_ME}' < /dev/null 2>/dev/null || true
docker exec "$C" sh -c "mysql -uroot -p'${MYSQL_ROOT_PASSWORD:-CHANGE_ME}' < /tmp/setup.sql" 2>/dev/null
docker exec "$C" chmod -R 0777 /opt/vulnlab
echo "installed profile=$PROFILE"
