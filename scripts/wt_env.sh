#!/bin/bash
echo '--- proxy process ---'
ps -p 1108 -o cmd= 2>/dev/null | cut -c1-220
echo '--- proxy listening ---'
ss -lntp 2>/dev/null | grep 9059

echo '--- chrome binaries ---'
find / -maxdepth 8 -type f \( -name 'chrome' -o -name 'chrome-headless-shell' -o -name 'chromium' \) 2>/dev/null | grep -v '^/proc' | head -10

echo '--- tool paths ---'
for t in google-chrome chromium chromium-browser node npx python3; do
  p=$(command -v "$t" 2>/dev/null)
  printf '%-18s %s\n' "$t" "${p:--}"
done

echo '--- playwright present? ---'
python3 -c 'import playwright, sys; print("playwright", playwright.__version__ if hasattr(playwright,"__version__") else "ok")' 2>&1 | head -2
