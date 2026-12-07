#!/bin/bash
F=/root/wt_dom_direct.html
echo "--- the injected input as the browser parsed it ---"
grep -o '<input[^>]*ch_slider_to_export_84[^>]*>' "$F" | head -2
echo
echo "--- do the injected attributes survive? ---"
printf 'autofocus occurrences : %s\n' "$(grep -c 'autofocus' "$F")"
printf 'onfocus occurrences   : %s\n' "$(grep -c 'onfocus' "$F")"
printf 'data-pwned occurrences: %s\n' "$(grep -c 'data-pwned' "$F")"
echo
echo "--- the <body> tag ---"
grep -o '<body[^>]*>' "$F" | head -1 | cut -c1-200
echo
echo "--- is the price block hidden by a class/style? look at the wrapping block ---"
python3 - <<'PY'
import re
html = open('/root/wt_dom_direct.html', encoding='utf-8', errors='replace').read()
i = html.find('ch_slider_to_export_84')
print("context before the input:")
print(re.sub(r'\s+', ' ', html[max(0, i-700):i])[-650:])
PY
echo
echo "--- CSP header from the live host ---"
timeout 40 curl -s -o /dev/null -D - --max-time 30 \
  'https://wondertech.ua/katalog/manufacturers/cooyee' 2>/dev/null | grep -iE 'content-security|^HTTP/' | head -5
