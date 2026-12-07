#!/bin/bash
# Step 6: enable hf_transfer + verify selective download via the official CLI.
set -e

if ! grep -q 'HF_HUB_ENABLE_HF_TRANSFER' /root/.bashrc; then
  echo 'export HF_HUB_ENABLE_HF_TRANSFER=1' >> /root/.bashrc
  echo "env added"
else
  echo "env already present"
fi

export HF_HUB_ENABLE_HF_TRANSFER=1
hf auth login --token "$(cat /root/.hf_token)" 2>&1 | tail -2
mkdir -p /root/hf-data/resume-test

echo "=== selective download (only one csv, into local dir) ==="
hf download --repo-type dataset Canstralian/pentesting_dataset --include "vulnerability_data_01.csv" \
  --local-dir /root/hf-data/resume-test 2>&1 | tail -4
ls -la /root/hf-data/resume-test/*.csv
head -2 /root/hf-data/resume-test/vulnerability_data_01.csv
echo "=== resume check: re-run same command (must be instant, already downloaded) ==="
time hf download --repo-type dataset Canstralian/pentesting_dataset --include "vulnerability_data_01.csv" \
  --local-dir /root/hf-data/resume-test 2>&1 | tail -2
