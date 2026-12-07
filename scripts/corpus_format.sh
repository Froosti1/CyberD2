#!/bin/bash
echo "=== sft25 sample records (kinds + structure) ==="
head -2 /root/datasets/sft25/train.jsonl | python3 -c "
import json, sys
for line in sys.stdin:
    d = json.loads(line)
    print('kind:', d.get('kind'))
    for m in d.get('messages', []):
        r = m.get('role')
        c = (m.get('content') or '')[:110].replace(chr(10), ' ')
        tc = 'tc=%d' % len(m.get('tool_calls') or []) if m.get('tool_calls') else ''
        print(f'  [{r}] {c} {tc}')
    print('---')
"
echo "=== train_v6.py expectations ==="
grep -n 'kind\|jsonl\|messages\|tool_calls' /root/train_v6.py | head -16
