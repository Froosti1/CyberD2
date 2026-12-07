#!/bin/bash
# Install Chrome for Testing (full browser, no snap) for browser_proof.py
set -e
cd /root
curl -s -m 60 https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json -o /root/cft.json
URL=$(python3 - <<'PY'
import json
d = json.load(open("/root/cft.json"))
print([x["url"] for x in d["channels"]["Stable"]["downloads"]["chrome"] if x["platform"] == "linux64"][0])
PY
)
echo "URL=$URL"
curl -sL -m 900 "$URL" -o /root/chrome-linux64.zip
ls -lh /root/chrome-linux64.zip
rm -rf /opt/chrome
mkdir -p /opt/chrome
cd /opt/chrome
unzip -oq /root/chrome-linux64.zip
chmod +x /opt/chrome/chrome-linux64/chrome
/opt/chrome/chrome-linux64/chrome --version
echo DONE
