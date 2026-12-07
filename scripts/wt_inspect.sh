#!/bin/bash
# Show exactly how the app echoed the raw double quote back into the 404 page.
F=/root/wt_raw_rawquote.txt
echo "size=$(stat -c%s "$F") bytes"
echo "--- status line:"
head -c 300 "$F" | tr -d '\r' | head -1
echo "--- occurrences of the marker:"
grep -a -c 'wx7q1z' "$F"
echo "--- 70 chars before / 70 after the marker:"
grep -a -o '.\{70\}wx7q1z.\{70\}' "$F" | tr -d '\r' | head -5
echo "--- every hidden uri input:"
grep -a -o '<input type="hidden" name="uri"[^>]*>' "$F" | tr -d '\r' | head -3
echo "--- raw bytes right around the marker (od):"
grep -a -b -o 'wx7q1z' "$F" | head -1
echo "--- does any bare double quote survive inside the uri value:"
grep -a -o 'name="uri" value="[^>]\{0,120\}' "$F" | tr -d '\r' | head -3
