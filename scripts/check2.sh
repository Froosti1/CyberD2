set +e
DB=/root/.local/share/cyberstrike/cyberstrike.db
S=ses_e1cdc499fffe0b6owhskZdfz0p
Q() { timeout 12 sqlite3 -cmd ".timeout 4000" "$DB" "$1" 2>&1; }

echo "=== NOW ==="
date '+%H:%M:%S'
echo "runners=$(pgrep -fc cs-run.sh) load=$(cut -d' ' -f1-3 /proc/loadavg)"
echo "api=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4096/session)"

echo
echo "=== LAST 12 STEPS ==="
Q "select substr(datetime(time_created/1000,'unixepoch','localtime'),12,8)||' ['||coalesce(json_extract(data,'\$.tool'),'')||'] '||substr(replace(coalesce(json_extract(data,'\$.state.input'),json_extract(data,'\$.text'),''),char(10),' '),1,95) from part where session_id='$S' order by time_created desc limit 12;" | tac

echo
echo "=== TOOL REPETITION (top commands) ==="
Q "select count(*) c, substr(replace(coalesce(json_extract(data,'\$.state.input'),''),char(10),' '),1,90) from part where session_id='$S' and json_extract(data,'\$.type')='tool' group by 2 order by c desc limit 8;"

echo
echo "=== TIME SPAN ==="
Q "select 'first='||datetime(min(time_created)/1000,'unixepoch','localtime')||' last='||datetime(max(time_created)/1000,'unixepoch','localtime')||' minutes='||cast((max(time_created)-min(time_created))/60000 as int) from part where session_id='$S';"

echo
echo "=== IS IT STUCK? recent 5 min ==="
NOW=$(date +%s)
Q "select 'parts_last5min='||count(*) from part where session_id='$S' and time_created > (strftime('%s','now')-300)*1000;"

echo
echo "=== TEXT (last 3, full-ish) ==="
Q "select substr(replace(json_extract(data,'\$.text'),char(10),' '),1,260) from part where session_id='$S' and json_extract(data,'\$.type')='text' order by time_created desc limit 3;" | tac

echo
echo "=== OLLAMA PRESSURE ==="
ollama ps 2>/dev/null | head -3
echo "ollama_rss=$(ps -eo rss,comm | awk '/ollama/{s+=$1} END{printf "%.1f GB", s/1024/1024}')"
