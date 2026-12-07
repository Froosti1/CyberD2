set +e
U=http://testaspnet.vulnweb.com
echo "=== DNS ==="
getent hosts testaspnet.vulnweb.com 2>&1 | head -3
echo
echo "=== ROOT ==="
curl -s -o /tmp/t_root.html -w "code=%{http_code} size=%{size_download} time=%{time_total}\n" --max-time 25 "$U/" 2>&1
head -c 200 /tmp/t_root.html 2>/dev/null
echo
echo
echo "=== readnews id=1 ==="
curl -s -o /tmp/t_rn.html -w "code=%{http_code} size=%{size_download} time=%{time_total}\n" --max-time 25 "$U/readnews.aspx?id=1" 2>&1
head -c 200 /tmp/t_rn.html 2>/dev/null
echo
echo
echo "=== readnews id=1 (quote) ==="
curl -s -o /tmp/t_rn2.html -w "code=%{http_code} size=%{size_download}\n" --max-time 25 "$U/readnews.aspx?id=1%27" 2>&1
grep -oiE 'sql|syntax|error|exception|ODBC|OleDb' /tmp/t_rn2.html 2>/dev/null | sort -u | head -5
echo
echo "=== comments id=1 ==="
curl -s -o /tmp/t_cm.html -w "code=%{http_code} size=%{size_download}\n" --max-time 25 "$U/comments.aspx?id=1" 2>&1
echo
echo "=== search XSS ==="
curl -s -o /tmp/t_se.html -w "code=%{http_code} size=%{size_download}\n" --max-time 25 "$U/search.aspx?q=zzTESTzz" 2>&1
grep -c 'zzTESTzz' /tmp/t_se.html 2>/dev/null | sed 's/^/reflected_hits=/'
echo
echo "=== example.com control ==="
curl -s -o /dev/null -w "code=%{http_code} time=%{time_total}\n" --max-time 20 http://example.com/ 2>&1
