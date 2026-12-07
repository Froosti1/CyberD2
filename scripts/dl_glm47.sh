#!/bin/bash
# Parallel resumable download of GLM-4.7-Flash weights (48 shards).
set -u
LOG=/root/dl2.log
exec >"$LOG" 2>&1
set -x
R=zai-org/GLM-4.7-Flash
D=/root/hf/GLM-4.7-Flash
E="${HF_ENDPOINT:-https://huggingface.co}"
mkdir -p "$D"
cd "$D" || exit 1

echo "=== start $(date -Is) endpoint=$E"
for f in config.json generation_config.json tokenizer_config.json tokenizer.json chat_template.jinja special_tokens_map.json model.safetensors.index.json; do
  for i in 1 2 3; do
    curl -sL --retry 3 --retry-delay 3 -m 300 -o "$f" "$E/$R/resolve/main/$f" && break
    sleep 3
  done
done

dl() {
  f="$1"
  for i in 1 2 3 4 5 6 7 8; do
    if curl -sL -C - --retry 3 --retry-delay 5 --speed-limit 10240 --speed-time 120 -o "$f" "$E/$R/resolve/main/$f"; then
      sz=$(stat -c%s "$f" 2>/dev/null || echo 0)
      if [ "$sz" -gt 1000000 ]; then echo "OK $f $sz"; return 0; fi
    fi
    echo "RETRY $i $f"
    sleep 5
  done
  echo "FAIL $f"
  return 1
}
export -f dl
export R E

printf 'model-%05d-of-00048.safetensors\n' $(seq 1 48) | xargs -P 4 -n 1 bash -c 'dl "$0"'

echo "=== verify $(date -Is)"
python3 /root/verify_hf2.py
echo "=== DONE $(date -Is)"
touch /root/model2.done
