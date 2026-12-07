#!/bin/bash
# Download the bf16 base weights needed for QLoRA fine-tuning.
set -u
LOG=/root/dl-model.log
exec >"$LOG" 2>&1
set -x

export HF_HOME=/root/hf
mkdir -p /root/hf
cd /root

pip3 install --break-system-packages --no-cache-dir -q \
  -i https://pypi.tuna.tsinghua.edu.cn/simple hf_transfer 2>&1 | tail -3

echo "=== picking endpoint $(date -Is)"
for EP in https://hf-mirror.com https://huggingface.co; do
  code=$(curl -s -o /dev/null -m 20 -w "%{http_code}" "$EP/zai-org/GLM-4.7-Flash/resolve/main/config.json" || echo 000)
  echo "$EP -> $code"
  if [ "$code" = "200" ] || [ "$code" = "302" ]; then
    export HF_ENDPOINT="$EP"
    break
  fi
done
echo "HF_ENDPOINT=${HF_ENDPOINT:-default}"

python3 /root/dl_hf.py

echo "=== verify $(date -Is)"
du -sh /root/hf/GLM-4.7-Flash
python3 /root/verify_hf.py
echo "=== DL DONE $(date -Is)"
touch /root/model.done
