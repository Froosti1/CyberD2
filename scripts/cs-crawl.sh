#!/bin/bash
# cs-crawl.sh - start a CyberStrike hackbrowser crawl through the RUNNING server.
#
# Why: the CLI form (`cyberstrike hackbrowser`) boots its own server; if the systemd
# service already owns :4096 the CLI silently binds a random port and jumps over the
# server it was meant to feed. Going through the launch API keeps ONE instance, so
# captures land in the session the web UI shows.
#
# Usage: cs-crawl.sh <target-url> [steps]
set -euo pipefail
TARGET="${1:?usage: cs-crawl.sh <target-url> [steps]}"
STEPS="${2:-10}"
BASE="${CS_BASE:-http://127.0.0.1:4096}"

SID=$(curl -s -m 20 -X POST "$BASE/session" -H 'Content-Type: application/json' -d '{}' \
      | python3 -c 'import sys,json;print(json.load(sys.stdin).get("id",""))')
[ -n "$SID" ] || { echo "failed to create session" >&2; exit 1; }

echo "session=$SID"
curl -s -m 30 -X POST "$BASE/session/$SID/hackbrowser/launch" \
  -H 'Content-Type: application/json' \
  -d "{\"target\":\"$TARGET\",\"steps\":$STEPS}"
echo
echo "UI:  http://127.0.0.1:4096/session/$SID"
echo "stop: curl -s -X POST $BASE/session/hackbrowser/stop -H 'Content-Type: application/json' -d '{}'"
