#!/bin/bash
# Search HF for security/pentest/exploit/reporting datasets.
for q in pentest exploit-security vulnerability-report ctf security-instruction cwe cyber-offensive; do
  echo "=== $q ==="
  curl -s -m 30 "https://huggingface.co/api/datasets?search=$q&limit=8" \
    | python3 -c "import json,sys; [print(' -', d['id'], '|', (d.get('downloads') or 0), 'dl |', (d.get('tags') or [])[:3]) for d in json.load(sys.stdin)]" 2>/dev/null
done
