#!/bin/bash
cd /root/datasets/glm53ext/raw
for d in */; do
  echo "=== $d ==="
  find "$d" -type f | head -4
  f=$(find "$d" -type f \( -name '*.jsonl' -o -name '*.json' -o -name '*.parquet' -o -name '*.csv' \) | head -1)
  if [ -n "$f" ]; then
    case "$f" in
      *.jsonl|*.json)
        head -c 700 "$f" | python3 -c "import sys; print(sys.stdin.read()[:600])" 2>/dev/null; echo;;
      *.parquet)
        python3 -c "
import pandas as pd
df = pd.read_parquet('$f')
print('cols:', list(df.columns)[:8])
print('rows:', len(df))
print(df.head(2).to_string()[:600])
" 2>/dev/null;;
      *) head -c 400 "$f"; echo;;
    esac
  fi
done
